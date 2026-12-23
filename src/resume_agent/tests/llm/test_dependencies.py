"""``llm`` is a self-contained layer: it imports neither the parser, the validator nor the model."""
import re
from pathlib import Path

import resume_agent.llm


def test_llm_imports_only_itself():
    for path in Path(resume_agent.llm.__file__).parent.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        used = re.findall(r"^\s*(?:from|import)\s+(resume_agent[\w.]*|\.[\w.]*)", source, re.M)
        assert all(name.startswith("resume_agent.llm") for name in used), f"{path.name}: {used}"
