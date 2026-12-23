"""python -m resume_agent.workflow.cli resume.pdf [--model NAME] [--json]

Exit code: 0 valid, 1 valid with warnings or needs review, 2 rejected or bad input.
"""
import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from resume_agent.llm import LlmSettings
from resume_agent.model.validation import Status, ValidationReport

_EXIT = {Status.VALID: 0, Status.VALID_WITH_WARNINGS: 1, Status.NEEDS_REVIEW: 1, Status.REJECTED: 2}


def summary(name: str, report: ValidationReport) -> List[str]:
    overall = report.confidence
    note = "" if overall is None else f"  confidence {overall.score:.1f}" + ("" if overall.verified else " (unverified)")
    lines = [f"{name}: {report.status.value}{note}"]
    for key, section in report.sections.items():
        percent = section.grounding.percent if section.grounding else None
        grounding = "n/a" if percent is None else f"{percent:.1f}%"
        score = "" if section.confidence is None else f"confidence {section.confidence.score:.1f}"
        caps = section.confidence.caps if section.confidence else []
        lines.append(f"  {key:18} {section.status.value:20} grounding {grounding:7} {score}")
        lines += [f"      limited: {reason}" for reason in caps]
        lines += [f"      [{i.severity.value}] {i.code} {i.location or ''}: {i.message}" for i in section.issues]
    lines += [f"  [{i.severity.value}] {i.code}: {i.message}" for i in report.issues]
    lines.append("model review: " + ("not needed" if not report.reviews else ""))
    for r in report.reviews:
        lines.append(f"  {r.task} ({r.section}, {r.location}): {r.outcome.value} {r.message}".rstrip())
        for block in r.proposal:
            first = block.lines[0][:60] if block.lines else ""
            lines.append(f"    -> {block.section}, {len(block.lines)} lines: {first}")
    return lines


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Parse, validate and, where needed, review a resume.")
    parser.add_argument("pdf")
    parser.add_argument("--model", default=LlmSettings().model)
    parser.add_argument("--json", action="store_true", help="print the whole report as JSON")
    args = parser.parse_args(argv)
    path = Path(args.pdf)
    if not path.is_file():
        print(f"error: no such PDF: {path}", file=sys.stderr)
        return 2
    try:
        from resume_agent.workflow.factory import build_workflow
    except ModuleNotFoundError as error:
        if not (error.name or "").startswith("langgraph"):
            raise
        print("error: LangGraph is not installed: uv pip install langgraph", file=sys.stderr)
        return 2
    report = build_workflow(llm=LlmSettings(model=args.model)).run(path)
    if args.json:
        print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
    else:
        print("\n".join(summary(path.name, report)))
    return _EXIT[report.status]


if __name__ == "__main__":
    sys.exit(main())
