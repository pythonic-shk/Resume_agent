"""python -m resume_agent.parser.cli resume.pdf [--debug debug.pdf] [--log headings.jsonl]"""
import json
import sys
from pathlib import Path

from .factory import build_parser

USAGE = __doc__


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(USAGE)
        return 2
    option = lambda flag: argv[argv.index(flag) + 1] if flag in argv else None
    path = Path(argv[0])
    if not path.is_file():
        print(f"error: no such PDF: {path}\n"
              "The PDF is a file path (slashes), e.g. src/resume_agent/sample_resume/cv1.pdf, "
              "relative to the folder you run the command from.", file=sys.stderr)
        return 2
    raw = build_parser().parse(path, debug=option("--debug"), heading_log=option("--log"))
    print(json.dumps(raw.data, indent=2, ensure_ascii=False))
    for flag, what in (("--log", "heading log"), ("--debug", "debug PDF")):
        if option(flag):
            print(f"{what}: {Path(option(flag)).resolve()}", file=sys.stderr)
    unknown = [w for w in raw.data["warnings"] if w.startswith("unrecognised heading")]
    if option("--log"):
        print(f"unrecognised headings logged: {len(unknown)}", file=sys.stderr)
    return 0 if raw.is_valid else 1


if __name__ == "__main__":
    sys.exit(main())