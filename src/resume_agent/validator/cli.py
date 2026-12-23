"""python -m resume_agent.validator.cli resume.pdf [--json]

Parses the PDF with the parser, validates the result, prints a summary (or the whole report as JSON).
Exit code: 0 valid, 1 valid with warnings or needs review, 2 rejected or bad input.
"""
import json
import sys
from pathlib import Path

from resume_agent.model.validation import Status
from resume_agent.parser.factory import build_parser
from resume_agent.validator.factory import build_validator


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    path = Path(argv[0])
    if not path.is_file():
        print(f"error: no such PDF: {path}", file=sys.stderr)
        return 2
    report = build_validator().validate(build_parser().parse(path), path)
    if "--json" in argv:
        print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
    else:
        overall = report.confidence
        note = "" if overall is None else f"  confidence {overall.score:.1f}" + ("" if overall.verified else " (unverified)")
        print(f"{path.name}: {report.status.value}{note}")
        for name, section in report.sections.items():
            percent = section.grounding.percent if section.grounding else None
            shown = "n/a (scan)" if percent is None else f"{percent:.1f}%"
            print(f"  {name:18} {section.status.value:20} grounding {shown:10} confidence {section.confidence.score:.1f}")
            for issue in section.issues:
                print(f"      [{issue.severity.value}] {issue.code} {issue.location or ''}: {issue.message}")
        for issue in report.issues:
            print(f"  [{issue.severity.value}] {issue.code}: {issue.message}")
    return {Status.VALID: 0, Status.VALID_WITH_WARNINGS: 1, Status.NEEDS_REVIEW: 1, Status.REJECTED: 2}[report.status]


if __name__ == "__main__":
    sys.exit(main())
