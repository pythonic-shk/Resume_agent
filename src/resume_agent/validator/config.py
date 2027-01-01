"""Numbers that tune the validator. Pass your own instance to change them."""
import datetime
from typing import Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from resume_agent.model.validation import Severity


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
    confidence_version: str = "2"
    rules_weight: float = 0.40
    grounding_weight: float = 0.40
    provenance_weight: float = 0.20
    error_cap: float = 60.0
    low_grounding: float = 0.90
    low_grounding_cap: float = 50.0
    unverified_cap: float = 50.0
    # highest section score when an issue of this code is present: 50 data lost or misplaced,
    # 75 one value doubtful, 90 cosmetic. Starting values, not yet calibrated.
    issue_caps: Dict[str, float] = Field(default_factory=lambda: {
        "DATES_MISSED": 50.0, "TOTAL_EXPERIENCE_MISSED": 50.0, "FURNITURE_IN_ENTRY": 50.0,
        "PROFILE_HOLDS_SECTION_TEXT": 50.0, "FURNITURE_IN_LIST": 75.0, "PHONE_MISSED": 75.0,
        "EMAIL_MISSED": 75.0, "NAME_NOT_PROMINENT": 75.0, "SPACED_HEADING_IN_PROFILE": 75.0,
        "SECTION_EMPTY": 75.0, "PLACEHOLDER_VALUE": 75.0, "PROFICIENCY_AMONG_SKILLS": 75.0,
        "DUPLICATE_LINK": 90.0, "LABEL_AS_ITEM": 90.0, "DATE_RANGE_SPLIT": 50.0,
        "SKILLS_IN_PROFILE": 50.0, "SECTION_CUT_SHORT": 50.0, "ENTRIES_MERGED": 75.0,
        "PROFICIENCY_IN_LANGUAGES": 75.0, "ADDRESS_IN_PROFILE": 75.0, "LINK_IN_PROFILE": 75.0,
        "EDUCATION_IN_PROFILE": 75.0, "LINK_TEXT_NOT_ADDRESS": 75.0, "SECTION_AMBIGUOUS": 75.0,
        "STRAY_CONTACT": 75.0, "STRAY_DATE": 75.0, "SENTENCE_IN_SKILLS": 75.0, "SKILL_LIST_ELSEWHERE": 90.0,
        "DATE_UNPARSEABLE": 75.0, "START_DATE_MISSING": 75.0, "ENTRY_EMPTY": 75.0, "DUPLICATE_CONTENT": 75.0,
        "FONT_SHIFT": 90.0, "POSSIBLE_ADDRESS": 90.0, "PHONE_DIGIT_COUNT": 75.0, "UNSECTIONED_TEXT": 75.0,
        "HIDDEN_TEXT": 40.0, "CONTROL_CHAR_ANOMALY": 75.0, "GARBLED_TEXT": 75.0, "TEMPLATE_CONTENT": 75.0,
        "TEXT_OVERLAP": 75.0, "TEXT_CLIPPED": 75.0, "SECTION_OVERLAP": 75.0, "OCR_LOW_CONFIDENCE": 50.0})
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
