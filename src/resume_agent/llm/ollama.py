"""``LlmClient`` for Ollama's /api/chat, using only the standard library."""
import http.client
import json
import socket
import time
import urllib.error
import urllib.request
from typing import Optional

from resume_agent.llm.client import (LlmClient, LlmError, LlmFailure, LlmRequest, LlmResponse,
                                               LlmTimings)
from resume_agent.llm.config import LlmSettings


class OllamaClient(LlmClient):
    def __init__(self, settings: Optional[LlmSettings] = None):
        self._settings = settings or LlmSettings()
        # a local server must not be reached through a system proxy
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def complete(self, request: LlmRequest) -> LlmResponse:
        limit = request.timeout_seconds or self._settings.timeout_seconds
        start = time.monotonic()
        parts, first, last = [], None, {}
        try:
            with self._opener.open(self._http_request(request), timeout=limit) as stream:
                for raw in stream:  # one JSON object per line
                    if time.monotonic() - start > limit:
                        raise LlmError(LlmFailure.TIMEOUT, f"no complete answer within {limit:g} s")
                    last = json.loads(raw)
                    if last.get("error"):
                        raise LlmError(LlmFailure.UNAVAILABLE, last["error"])
                    piece = (last.get("message") or {}).get("content", "")
                    if piece and first is None:
                        first = time.monotonic() - start
                    parts.append(piece)
                    if last.get("done"):
                        break
        except urllib.error.HTTPError as error:
            raise LlmError(LlmFailure.UNAVAILABLE, f"HTTP {error.code}: {error.read().decode(errors='replace')[:200]}")
        except socket.timeout:
            raise LlmError(LlmFailure.TIMEOUT, f"nothing received for {limit:g} s")
        except urllib.error.URLError as error:
            kind = LlmFailure.TIMEOUT if isinstance(error.reason, socket.timeout) else LlmFailure.UNAVAILABLE
            raise LlmError(kind, f"{self._settings.base_url}: {error.reason}")
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise LlmError(LlmFailure.UNAVAILABLE, f"broken response: {error}")

        if not last.get("done"):
            raise LlmError(LlmFailure.UNAVAILABLE, "the connection closed before the answer finished")
        if last.get("done_reason") == "length":
            raise LlmError(LlmFailure.TRUNCATED, f"hit the limit of {self._settings.max_output_tokens} tokens")
        return LlmResponse(text="".join(parts), model=self._settings.model,
                           timings=self._timings(last, time.monotonic() - start, first))

    def _http_request(self, request: LlmRequest) -> urllib.request.Request:
        s = self._settings
        body = {"model": s.model, "stream": True, "think": s.think, "keep_alive": s.keep_alive,
                "format": request.reply_schema,
                "messages": [{"role": "system", "content": request.system},
                             {"role": "user", "content": request.prompt}],
                "options": {"temperature": s.temperature, "num_ctx": s.context_tokens,
                            "num_predict": s.max_output_tokens}}
        return urllib.request.Request(s.base_url.rstrip("/") + "/api/chat", data=json.dumps(body).encode(),
                                      headers={"Content-Type": "application/json"})

    @staticmethod
    def _timings(last: dict, total: float, first: Optional[float]) -> LlmTimings:
        count, duration = last.get("eval_count"), last.get("eval_duration")  # durations are in ns
        load = last.get("load_duration")
        return LlmTimings(total_seconds=total, first_token_seconds=first,
                          load_seconds=None if load is None else load / 1e9,
                          prompt_tokens=last.get("prompt_eval_count"), output_tokens=count,
                          tokens_per_second=count / (duration / 1e9) if count and duration else None)
