"""How a model review moves the confidence score. Only the outcome counts; the model is never
asked how sure it is."""
from typing import List, Optional

from resume_agent.model.validation import ReviewOutcome, SectionConfidence, ValidationReport
from resume_agent.validator.confidence import ConfidenceScorer
from resume_agent.validator.config import ValidatorSettings


class ReviewScorer:
    def __init__(self, settings: Optional[ValidatorSettings] = None):
        self._settings = settings or ValidatorSettings()
        self._scorer = ConfidenceScorer(self._settings)

    def apply(self, report: ValidationReport) -> ValidationReport:
        """A copy of a reviewed report with section and resume scores adjusted."""
        if not report.reviews or report.confidence is None:
            return report
        sections = dict(report.sections)
        for name in {r.section for r in report.reviews}:
            section = sections[name]
            outcomes = [r.outcome for r in report.reviews if r.section == name]
            sections[name] = section.model_copy(update={"confidence": self._adjust(section.confidence, outcomes)})
        overall = self._scorer.resume(sections, report.confidence.coverage)
        return report.model_copy(update={"sections": sections, "confidence": overall})

    def _adjust(self, confidence: SectionConfidence, outcomes: List[ReviewOutcome]) -> SectionConfidence:
        s, score, caps = self._settings, confidence.score, list(confidence.caps)
        unanswered = ReviewOutcome.REJECTED in outcomes or ReviewOutcome.FAILED in outcomes
        if ReviewOutcome.PROPOSED in outcomes:
            score = max(0.0, score - s.review_disagree_penalty)
            caps.append("the model would group the lines differently")
        if unanswered:
            score = min(score, s.review_unanswered_cap)
            caps.append("flagged, and the model review gave no usable answer")
        capped_by_check = any(reason in s.issue_caps for reason in caps)  # a model's "fine" does not lift it
        if all(o == ReviewOutcome.UNCHANGED for o in outcomes) and not capped_by_check:
            score = max(score, min(score + s.review_agree_bonus, s.review_agree_ceiling))
        return confidence.model_copy(update={"score": round(score, 1), "caps": caps})
