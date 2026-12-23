"""Times a model on a task shaped like the real review: group numbered lines into jobs.

    python -m resume_agent.llm.benchmark --model qwen3.8:27b-q8_0 --model gemma4:e4b
"""
import argparse
import statistics
import sys
import time
from typing import Callable, List, Optional, Sequence, Tuple

from pydantic import BaseModel

from resume_agent.llm.client import LlmClient, LlmError, LlmRequest
from resume_agent.llm.config import LlmSettings
from resume_agent.llm.ollama import OllamaClient
from resume_agent.llm.reply import parse_reply

_SYSTEM = ("You group the numbered lines of a resume's work experience into jobs. Every line belongs "
           "to exactly one job. Answer with line numbers only, as JSON.")


class Job(BaseModel):
    lines: List[int]


class Grouping(BaseModel):
    jobs: List[Job]


class BenchmarkTask:
    """A made-up work history of 12 jobs (96 lines), so the right answer is known."""

    JOBS, LINES_PER_JOB = 12, 8
    _BULLETS = ("Designed and operated the {0} service used by several internal teams",
                "Reduced the running time of the nightly {0} jobs by reworking the slowest queries",
                "Wrote automated tests and release checks for the {0} platform",
                "Mentored two engineers and reviewed their changes to the {0} code",
                "Moved the {0} workloads to containers and documented the runbooks",
                "Worked with product and support staff to plan the {0} roadmap")
    _AREAS = ("billing", "search", "payments", "reporting", "inventory", "identity",
              "messaging", "analytics", "pricing", "shipping", "catalogue", "support")

    def request(self, run_id: str, timeout: float) -> LlmRequest:
        lines = []
        for j in range(self.JOBS):
            area = self._AREAS[j]
            lines.append(f"Software Engineer, {area.title()} Systems Ltd")
            lines.append(f"January {2000 + 2 * j} - December {2001 + 2 * j}")
            lines += [bullet.format(area) for bullet in self._BULLETS]
        numbered = "\n".join(f"{n}: {line}" for n, line in enumerate(lines, 1))
        # the id comes first so the server cannot reuse an earlier run's cached prompt
        return LlmRequest(system=_SYSTEM, prompt=f"Run {run_id}\n{numbered}",
                          reply_schema=Grouping.model_json_schema(), timeout_seconds=timeout)

    def correct(self, grouping: Grouping) -> bool:
        size = self.LINES_PER_JOB
        expected = [list(range(j * size + 1, (j + 1) * size + 1)) for j in range(self.JOBS)]
        return sorted(sorted(job.lines) for job in grouping.jobs) == expected


class Benchmark:
    def __init__(self, client: LlmClient, settings: LlmSettings, out: Callable[[str], None] = print,
                 task: Optional[BenchmarkTask] = None):
        self._client, self._settings, self._out = client, settings, out
        self._task = task or BenchmarkTask()

    def run(self, runs: int) -> bool:
        """True when every timed run gave a correct answer inside the time limit."""
        s = self._settings
        self._out(f"\n== {s.model}")
        stamp = str(time.time())
        first = self._call("load", f"{stamp}-load", s.load_timeout_seconds)
        if first[0] is None:
            return False
        results = [self._call(f"run {i}", f"{stamp}-{i}", s.timeout_seconds) for i in range(1, runs + 1)]
        times = [seconds for seconds, _ in results if seconds is not None]
        right = sum(ok for _, ok in results)
        if times:
            slow = sum(t > s.soft_timeout_seconds for t in times)
            self._out(f"  median {statistics.median(times):.1f} s, slowest {max(times):.1f} s, "
                      f"{slow} over {s.soft_timeout_seconds:g} s")
        self._out(f"  correct {right}/{runs}, answered in time {len(times)}/{runs}")
        return right == runs

    def _call(self, label: str, run_id: str, timeout: float) -> Tuple[Optional[float], bool]:
        """(seconds, or None when no answer arrived; whether the answer was right)."""
        seconds = None
        try:
            response = self._client.complete(self._task.request(run_id, timeout))
            t = response.timings
            seconds = t.total_seconds
            ok = self._task.correct(parse_reply(response, Grouping))
            verdict = "correct" if ok else "WRONG grouping"
        except LlmError as error:
            self._out(f"  {label}: FAILED {error}")
            return seconds, False
        shown = [f"total {seconds:.1f} s"]
        for name, value, unit in (("load", t.load_seconds, " s"), ("first token", t.first_token_seconds, " s"),
                                  ("prompt", t.prompt_tokens, " tok"), ("output", t.output_tokens, " tok"),
                                  ("speed", t.tokens_per_second, " tok/s")):
            if value is not None:
                shown.append(f"{name} {value:.1f}{unit}" if isinstance(value, float) else f"{name} {value}{unit}")
        self._out(f"  {label}: {', '.join(shown)}, {verdict}")
        return seconds, ok


def main(argv: Optional[Sequence[str]] = None) -> int:
    defaults = LlmSettings()
    parser = argparse.ArgumentParser(description="Time an Ollama model on the review task.")
    parser.add_argument("--model", action="append", help=f"repeat to compare (default {defaults.model})")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--url", default=defaults.base_url)
    args = parser.parse_args(argv)
    passed = True
    for model in args.model or [defaults.model]:
        settings = LlmSettings(model=model, base_url=args.url)
        passed = Benchmark(OllamaClient(settings), settings).run(args.runs) and passed
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
