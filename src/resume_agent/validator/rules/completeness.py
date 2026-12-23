"""Rules about the resume as a whole."""
from abc import ABC, abstractmethod
from typing import List, Optional

from ...model.validation import Issue, Severity
from ..config import ValidatorSettings


class ResumeRule(ABC):
    @abstractmethod
    def check(self, coverage: Optional[float], settings: ValidatorSettings) -> List[Issue]: ...


class CompletenessRule(ResumeRule):
    """Page text that no section cites may be something the parser dropped."""

    code = "PAGE_TEXT_UNASSIGNED"

    def check(self, coverage, settings):
        if coverage is None or coverage >= settings.min_coverage:
            return []
        return [Issue(code=self.code, severity=Severity.WARNING,
                      message=f"only {coverage:.0%} of the words on the pages belong to a section",
                      evidence={"coverage": round(coverage, 3)})]
