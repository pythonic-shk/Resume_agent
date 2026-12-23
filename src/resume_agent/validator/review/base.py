"""The contract of a review task."""
from abc import ABC, abstractmethod
from typing import Dict, List, Sequence

from pydantic import BaseModel, Field

from resume_agent.llm import LlmRequest, LlmResponse
from resume_agent.model.validation import ProposedBlock, ValidatedSection


class Finding(BaseModel):
    """Something suspicious: the numbered lines a model is to look at."""

    section: str
    location: str
    lines: List[str]
    candidates: List[int] = Field(default_factory=list)  # 1-based lines that raised the flag
    blocks: List[ProposedBlock] = Field(default_factory=list)  # ``lines`` as grouped now (one per job)


class ReviewRejected(Exception):
    """The model's answer did not pass the checks."""


def numbered(lines: Sequence[str]) -> str:
    return "\n".join(f"{n}: {line}" for n, line in enumerate(lines, 1))


class ReviewTask(ABC):
    name: str = ""

    @abstractmethod
    def find(self, sections: Dict[str, ValidatedSection]) -> List[Finding]:
        """What needs a second opinion. Must be empty for a clean resume."""

    @abstractmethod
    def request(self, finding: Finding) -> LlmRequest: ...

    @abstractmethod
    def verify(self, finding: Finding, response: LlmResponse) -> List[ProposedBlock]:
        """The checked proposal, empty when the model says nothing is wrong. Raises
        ``ReviewRejected`` or ``LlmError``."""
