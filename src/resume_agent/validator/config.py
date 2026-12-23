"""Numbers that tune the validator. Pass your own instance to change them."""
import datetime
from typing import Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..model.validation import Severity


class ValidatorSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    # bump when the grounding rules change, so stored percentages stay comparable
    grounding_version: str = "1"
    grounded_threshold: float = Field(0.98, ge=0, le=1)  # at or above: fully grounded
    minor_threshold: float = Field(0.85, ge=0, le=1)  # at or above: a few words differ
    bbox_tolerance: float = 1.0  # points of slack when deciding if a word is inside a box
    max_missing_words: int = 8  # how many unmatched words to quote as evidence
    # Text that cannot be compared with the PDF (a scan) is unverified, not verified:
    # a warning by default, so a scan never comes out as plain "valid".
    unverifiable_severity: Severity = Severity.WARNING

    # ------------------------------------------------------------ rules
    as_of: Optional[datetime.date] = None  # "today" for date rules; None = the real date
    experience_tolerance_months: int = 1
    min_coverage: float = Field(0.90, ge=0, le=1)  # page words that some section must cite

    # ------------------------------------------------------------ confidence
    confidence_version: str = "1"
    rules_weight: float = 0.40
    grounding_weight: float = 0.40
    provenance_weight: float = 0.20
    error_cap: float = 60.0
    low_grounding: float = 0.90
    low_grounding_cap: float = 50.0
    unverified_cap: float = 50.0
    section_weights: Dict[str, float] = Field(default_factory=lambda: {
        "work_experience": 3.0, "profile": 2.0, "contact": 2.0, "education": 2.0, "skills": 1.0})
    other_section_weight: float = 0.5
    critical_sections: tuple = ("profile", "contact", "work_experience", "education")
    mean_share: float = 0.6  # resume score = mean_share * mean + the rest * lowest critical

    # ------------------------------------------------------------ score after a model review
    review_agree_bonus: float = 5.0
    review_agree_ceiling: float = 95.0  # a score already above this stays as it is
    review_disagree_penalty: float = 15.0
    review_unanswered_cap: float = 50.0  # no answer, or one that failed the checks
