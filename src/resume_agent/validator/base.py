"""The rule framework. A rule looks at one section and reports issues; it never changes anything."""
from abc import ABC, abstractmethod
from typing import Any, List

from pydantic import BaseModel, ConfigDict

from resume_agent.model.resume import Resume
from resume_agent.model.validation import GroundingResult, Issue
from resume_agent.validator.adapters import Holder
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.source_text import SourceTextProvider


class SectionContext(BaseModel):
    """Everything a rule may look at for one section."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    value: Any
    resume: Resume
    holders: List[Holder]
    grounding: GroundingResult
    provider: SourceTextProvider
    settings: ValidatorSettings


class SectionRule(ABC):
    """One check. Add a rule by writing a class and registering it; no existing class changes."""

    code: str = ""

    @abstractmethod
    def check(self, ctx: SectionContext) -> List[Issue]: ...

    def applies_to(self, section_name: str) -> bool:
        return True
