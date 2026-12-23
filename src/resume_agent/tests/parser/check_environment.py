"""Run:  python check_environment.py [resume-name]   and send me the output if a test behaves differently
on your machine. It shows your versions, the file fingerprints and what the parser produces."""
import hashlib
import platform
import sys
from pathlib import Path

import pydantic
import pymupdf

from resume_agent.parser import build_parser

HERE = Path(__file__).parent
name = sys.argv[1] if len(sys.argv) > 1 else "two-column"
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()[:12] if Path(p).exists() else "MISSING"

print("python   ", platform.python_version())
print("pymupdf  ", pymupdf.__version__)
print("pydantic ", pydantic.VERSION)
print("tests sha", digest(HERE / "test_resume_parser.py"), digest(HERE / "test_schema.py"))
print(f"{name}.pdf sha", digest(HERE / "resumes" / f"{name}.pdf"))
raw = build_parser().parse(HERE / "resumes" / f"{name}.pdf")
print("\nschema valid:", raw.is_valid, [(i.location, i.message) for i in raw.evaluation.issues])
print("sections    :", [k for k in raw.data if k != "warnings"])
print("warnings    :", raw.data["warnings"])
for key in ("skills", "languages", "links"):
    if key in raw.data:
        print(f"{key:12}:", raw.data[key]["items"])
for entry in raw.data.get("work_experience", []):
    print("job         :", entry.get("dates"), "|", entry["lines"][0])
