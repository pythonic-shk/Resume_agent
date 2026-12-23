"""The result of validating a parsed resume, one typed record per section.

These models only describe verdicts. They never change the parsed models (Profile, Contact...),
so the parser's output stays exactly what the parser produced; a corrected value, when there is
one, sits beside the original.
"""
from enum import Enum
from typing import Any, Dict, Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field, computed_field

T = TypeVar("T")


class Severity(str, Enum):
    INFO = "info"  # worth knowing, changes nothing
    WARNING = "warning"  # usable, but look at it
    ERROR = "error"  # do not trust without review


class Status(str, Enum):
    VALID = "valid"
    VALID_WITH_WARNINGS = "valid_with_warnings"
    NEEDS_REVIEW = "needs_review"
    REJECTED = "rejected"  # the JSON does not even fit the schema


class Issue(BaseModel):
    """One finding. ``code`` is stable and meant for machines; ``message`` is for people."""

    code: str
    severity: Severity
    message: str
    section: Optional[str] = None
    location: Optional[str] = None  # e.g. "entry 2", "skills.items[3]"
    evidence: Dict[str, Any] = Field(default_factory=dict)


class GroundingLevel(str, Enum):
    GROUNDED = "grounded"
    MINOR = "minor"  # a few words differ: normalisation, wrapping
    UNGROUNDED = "ungrounded"  # much of it is not in the PDF at the cited place
    NOT_VERIFIABLE = "not_verifiable"  # no text layer (scan) or nothing cited


class UnitGrounding(BaseModel):
    """How well one piece of output (a skill, a line, a field) is found in the PDF."""

    label: str
    matched: int
    total: int
    ratio: Optional[float] = None
    level: GroundingLevel
    missing: List[str] = Field(default_factory=list)  # first words that were not found


class GroundingResult(BaseModel):
    """Share of the output's words that are in the PDF at the cited positions.

    Deterministic: a pure function of the parsed JSON and the PDF (see ``version``).
    """

    version: str
    verifiable: bool
    matched: int = 0
    total: int = 0
    ratio: Optional[float] = None  # None when nothing could be verified
    utilisation: Optional[float] = None  # share of the cited text that the output used
    units: List[UnitGrounding] = Field(default_factory=list)

    @computed_field  # type: ignore[misc]
    @property
    def percent(self) -> Optional[float]:
        return None if self.ratio is None else round(self.ratio * 100, 1)


class SectionConfidence(BaseModel):
    """A 0-100 score for one section. A ranking aid, not a probability of being correct."""

    score: float
    rules: float  # 0-1: weighted share of rules passed
    grounding: Optional[float] = None  # 0-1; None when it could not be checked
    provenance: float  # 0-1: how sure we are the parser filed this under the right section
    verified: bool = True  # False when (part of) the text could not be compared with the PDF
    caps: List[str] = Field(default_factory=list)  # why the score was limited


class ResumeConfidence(BaseModel):
    score: float
    verified: bool = True
    weighted_mean: float
    lowest_critical: Optional[float] = None
    coverage: Optional[float] = None  # share of the page words that some section cites


class ValidatedSection(BaseModel, Generic[T]):
    """A parsed section together with its verdict."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    value: T  # the parsed section, untouched
    status: Status
    issues: List[Issue] = Field(default_factory=list)
    grounding: Optional[GroundingResult] = None
    confidence: Optional[SectionConfidence] = None


class ReviewOutcome(str, Enum):
    UNCHANGED = "unchanged"  # the model found nothing wrong
    PROPOSED = "proposed"  # a checked regrouping, for a person to accept
    REJECTED = "rejected"  # the answer did not pass the checks
    FAILED = "failed"  # no answer


class ProposedBlock(BaseModel):
    """Lines that belong together, copied from the parsed resume. The model writes none of them."""

    section: str
    lines: List[str]
    dates: Optional[str] = None


class ReviewResult(BaseModel):
    task: str
    section: str
    location: str
    outcome: ReviewOutcome
    message: str = ""
    proposal: List[ProposedBlock] = Field(default_factory=list)


class ValidationReport(BaseModel):
    """What the validator returns for one resume."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    source_file: str
    status: Status
    sections: Dict[str, ValidatedSection[Any]] = Field(default_factory=dict)
    issues: List[Issue] = Field(default_factory=list)  # about the resume as a whole
    versions: Dict[str, str] = Field(default_factory=dict)  # versions of the rule sets used
    confidence: Optional[ResumeConfidence] = None  # None when the JSON was rejected
    reviews: List[ReviewResult] = Field(default_factory=list)

    def all_issues(self) -> List[Issue]:
        return self.issues + [i for s in self.sections.values() for i in s.issues]

    def section(self, name: str) -> ValidatedSection[Any]:
        return self.sections[name]
