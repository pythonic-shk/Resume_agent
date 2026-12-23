"""Phase 4a: the LLM clients and the benchmark, against a stand-in HTTP server."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from pydantic import BaseModel

from resume_agent.llm import LlmError, LlmFailure, LlmRequest, LlmResponse, LlmSettings
from resume_agent.llm.benchmark import Benchmark, BenchmarkTask
from resume_agent.llm.fake import FakeLlmClient
from resume_agent.llm.ollama import OllamaClient
from resume_agent.llm.reply import parse_reply

REQUEST = LlmRequest(system="s", prompt="p", reply_schema={"type": "object"})
DONE = {"done": True, "done_reason": "stop", "eval_count": 20, "eval_duration": 2_000_000_000,
        "load_duration": 500_000_000, "prompt_eval_count": 7, "message": {"content": ""}}


def chunk(text):
    return {"done": False, "message": {"content": text}}


@pytest.fixture
def server():
    """Set ``script``: (status, chunks, delay before each chunk). ``seen`` holds request bodies."""

    class State:
        script, seen = (200, [DONE], 0.0), []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            State.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            status, chunks, delay = State.script
            self.send_response(status)
            self.end_headers()
            try:
                for item in chunks:
                    time.sleep(delay)
                    self.wfile.write((json.dumps(item) + "\n").encode())
                    self.wfile.flush()
            except OSError:
                pass  # the client gave up

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    State.url = f"http://127.0.0.1:{httpd.server_port}"
    yield State
    httpd.shutdown()
    httpd.server_close()


def client(url, **settings):
    return OllamaClient(LlmSettings(base_url=url, **settings))


def failure(c, request=REQUEST):
    with pytest.raises(LlmError) as caught:
        c.complete(request)
    return caught.value.failure


def test_answer_is_joined_and_timed_and_settings_are_sent(server):
    server.script = (200, [chunk('{"a":'), chunk(" 1}"), DONE], 0.0)
    reply = client(server.url, model="gemma4:e4b").complete(REQUEST)
    assert reply.text == '{"a": 1}' and reply.timings.tokens_per_second == 10
    assert reply.timings.load_seconds == 0.5 and reply.timings.first_token_seconds is not None
    sent = server.seen[-1]
    assert sent["model"] == "gemma4:e4b" and sent["think"] is False and sent["format"] == {"type": "object"}
    assert sent["options"]["temperature"] == 0 and sent["options"]["num_predict"] == 600


@pytest.mark.parametrize("script,expected", [
    ((404, [{"error": "model not found"}], 0.0), LlmFailure.UNAVAILABLE),
    ((200, [{"error": "out of memory"}], 0.0), LlmFailure.UNAVAILABLE),
    ((200, [chunk("{")], 0.0), LlmFailure.UNAVAILABLE),  # cut off
    ((200, [chunk("{"), dict(DONE, done_reason="length")], 0.0), LlmFailure.TRUNCATED),
    ((200, [chunk("a"), chunk("b"), chunk("c"), DONE], 0.2), LlmFailure.TIMEOUT),  # too slow overall
    ((200, [DONE], 1.0), LlmFailure.TIMEOUT),  # silent
])
def test_failures_are_typed(server, script, expected):
    server.script = script
    assert failure(client(server.url, timeout_seconds=0.45)) == expected


def test_no_server_is_unavailable():
    assert failure(client("http://127.0.0.1:1")) == LlmFailure.UNAVAILABLE


class Answer(BaseModel):
    lines: list


@pytest.mark.parametrize("text", ['{"lines": [1]}', '```json\n{"lines": [1]}\n```'])
def test_a_good_reply_is_parsed(text):
    assert parse_reply(LlmResponse(text=text, model="m"), Answer).lines == [1]


@pytest.mark.parametrize("text", ["Sure! Here are the lines.", '{"rows": [1]}', '{"lines": "1"}', ""])
def test_a_bad_reply_is_rejected(text):
    with pytest.raises(LlmError) as caught:
        parse_reply(LlmResponse(text=text, model="m"), Answer)
    assert caught.value.failure == LlmFailure.BAD_REPLY


def right_answer():
    return json.dumps({"jobs": [{"lines": list(range(j * 8 + 1, j * 8 + 9))} for j in range(12)]})


def test_benchmark_passes_only_when_every_run_is_right():
    log, settings = [], LlmSettings()
    fake = FakeLlmClient(right_answer(), right_answer(), right_answer())
    assert Benchmark(fake, settings, log.append).run(2)
    assert fake.requests[0].timeout_seconds == 300 and fake.requests[1].timeout_seconds == 60
    assert fake.requests[1].prompt != fake.requests[2].prompt  # no cached prompt
    bad = FakeLlmClient(right_answer(), '{"jobs": []}', LlmError(LlmFailure.TIMEOUT, "slow"))
    assert not Benchmark(bad, settings, log.append).run(2)
    assert any("WRONG grouping" in line for line in log) and any("FAILED timeout" in line for line in log)


def test_benchmark_stops_when_the_model_cannot_load():
    fake = FakeLlmClient(LlmError(LlmFailure.UNAVAILABLE, "no server"))
    assert not Benchmark(fake, LlmSettings(), lambda line: None).run(3)
    assert len(fake.requests) == 1


def test_the_task_has_its_known_size():
    request = BenchmarkTask().request("x", 1)
    assert "\n96: " in request.prompt and 6000 < len(request.prompt) < 10000
