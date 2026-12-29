"""python -m resume_agent.ui"""
import os
import subprocess
import sys
from pathlib import Path


def command(app: Path) -> list:
    return [sys.executable, "-m", "streamlit", "run", str(app),
            "--server.address=localhost",  # resumes are personal data: this machine only
            "--browser.gatherUsageStats=false"]


def main() -> int:
    try:
        import streamlit  # noqa: F401
    except ModuleNotFoundError:
        print("error: Streamlit is not installed: uv pip install streamlit", file=sys.stderr)
        return 2
    here = Path(__file__).resolve()
    source = str(here.parents[2])  # so the page can import resume_agent without an install
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [source, os.environ.get("PYTHONPATH")])))
    try:
        return subprocess.call(command(here.parent / "app.py") + sys.argv[1:], env=env)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
