"""The work of each step, as plain methods: testable without LangGraph."""
from pathlib import Path
from typing import TypedDict

from resume_agent.model.resume import RawResume
from resume_agent.model.validation import ValidationReport
from resume_agent.validator.review.reviewer import Reviewer
from resume_agent.validator.review.scoring import ReviewScorer


class ResumeState(TypedDict, total=False):
    path: str
    raw: RawResume
    report: ValidationReport


class ResumeSteps:
    """``parser`` has ``parse(path)``; ``validator`` has ``validate(raw, path)``."""

    def __init__(self, parser, validator, reviewer: Reviewer, scorer: ReviewScorer):
        self._parser, self._validator = parser, validator
        self._reviewer, self._scorer = reviewer, scorer

    def parse(self, state: ResumeState) -> ResumeState:
        return {"raw": self._parser.parse(state["path"])}

    def validate(self, state: ResumeState) -> ResumeState:
        return {"report": self._validator.validate(state["raw"], Path(state["path"]))}

    def needs_review(self, state: ResumeState) -> bool:
        return self._reviewer.needed(state["report"])

    def review(self, state: ResumeState) -> ResumeState:
        return {"report": self._reviewer.review(state["report"])}

    def score(self, state: ResumeState) -> ResumeState:
        return {"report": self._scorer.apply(state["report"])}
