"""Running the workflow on an uploaded file."""
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict

from pydantic import BaseModel

from resume_agent.llm import LlmSettings
from resume_agent.model.validation import ValidationReport
from resume_agent.workflow.factory import build_workflow


class Analysis(BaseModel):
    filename: str
    pdf: bytes
    model: str
    data: Dict[str, Any]  # the parsed JSON
    report: ValidationReport


class AnalysisService:
    def __init__(self, workflow_builder: Callable = None):
        self._build = workflow_builder or (lambda model: build_workflow(llm=LlmSettings(model=model)))

    def analyse(self, pdf: bytes, filename: str, model: str) -> Analysis:
        name = Path(filename).name or "resume.pdf"  # never a path from the browser
        with tempfile.TemporaryDirectory() as folder:  # the workflow reads from a path
            path = Path(folder) / name
            path.write_bytes(pdf)
            state = self._build(model).run_state(str(path))
        return Analysis(filename=name, pdf=pdf, model=model, data=state["raw"].data, report=state["report"])
