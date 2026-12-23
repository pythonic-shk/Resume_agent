import json
import sys
from pathlib import Path

from resume_agent.workflow.cli import summary
from resume_agent.workflow.factory import build_workflow


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python -m resume_agent.main <resume.pdf>")
    path = Path(sys.argv[1])
    if not path.is_file():
        sys.exit(f"no such PDF: {path}")

    state = build_workflow().run_state(str(path))

    print(json.dumps(state["raw"].data, indent=2, ensure_ascii=False))
    print("\n".join(summary(path.name, state["report"])))


if __name__ == "__main__":
    main()
