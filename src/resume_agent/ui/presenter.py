"""Turning a report into what the screen shows."""
from typing import List, Optional

from pydantic import BaseModel

from resume_agent.model.validation import ValidationReport


class SectionView(BaseModel):
    name: str
    status: str
    score: Optional[float]
    grounding: Optional[float]
    notes: List[str]


class ReportPresenter:
    def headline(self, report: ValidationReport):
        """(status, score or None, verified)."""
        overall = report.confidence
        return (report.status.value.replace("_", " "), None if overall is None else overall.score,
                overall is not None and overall.verified)

    def sections(self, report: ValidationReport) -> List[SectionView]:
        views = []
        for name, section in report.sections.items():
            confidence = section.confidence
            notes = [f"{i.severity.value}: {i.message}" for i in section.issues]
            notes += [f"score limited: {reason}" for reason in (confidence.caps if confidence else [])]
            views.append(SectionView(
                name=name, status=section.status.value.replace("_", " "),
                score=None if confidence is None else confidence.score,
                grounding=section.grounding.percent if section.grounding else None, notes=notes))
        return views

    def general_notes(self, report: ValidationReport) -> List[str]:
        return [f"{i.severity.value}: {i.message}" for i in report.issues]
