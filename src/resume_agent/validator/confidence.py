"""The confidence score. Deterministic: a pure function of the validation results.

It is a score for ranking and routing, not the probability that a section is correct.
"""
from typing import Dict, List, Optional, Sequence

from resume_agent.model.resume import OTHER_PREFIX
from resume_agent.model.validation import (Issue, ResumeConfidence, SectionConfidence, Severity, ValidatedSection,
                                GroundingLevel, GroundingResult)
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.rules import SectionRule

_WEIGHT = {Severity.ERROR: 3, Severity.WARNING: 1, Severity.INFO: 0}
_NOT_A_FAILURE = "GROUND_NOT_VERIFIABLE"  # nothing was found wrong; handled by a cap instead


class ProvenanceEstimator:
    """How the parser chose the section, estimated from what it reports today. It does not yet
    say whether a heading matched exactly, by keyword or by fuzzy match."""

    UNKNOWN_HEADING, GUESSED, DIRECT = 0.4, 0.6, 1.0

    def estimate(self, name: str, warnings: Sequence[str]) -> float:
        if name.startswith(OTHER_PREFIX):
            return self.UNKNOWN_HEADING
        guessed = any(w.startswith("unrecognised heading") and w.endswith(f"(filed under {name})")
                      for w in warnings)
        return self.GUESSED if guessed else self.DIRECT


class ConfidenceScorer:
    def __init__(self, settings: ValidatorSettings, provenance: Optional[ProvenanceEstimator] = None):
        self._settings = settings
        self._provenance = provenance or ProvenanceEstimator()

    def section(self, name: str, rules: Sequence[SectionRule], failed: Dict[int, List[Issue]],
                grounding: GroundingResult, warnings: Sequence[str]) -> SectionConfidence:
        """``rules`` are those that applied; ``failed`` maps a rule's index to what it reported."""
        s = self._settings
        total = sum(_WEIGHT[r.severity] for r in rules)
        lost = sum(max((_WEIGHT[i.severity] for i in issues if i.code != _NOT_A_FAILURE), default=0)
                   for issues in failed.values())
        passed = 1 - min(lost, total) / total if total else 1.0
        provenance = self._provenance.estimate(name, warnings)
        ratio = grounding.ratio if grounding.verifiable else None
        verified = ratio is not None and not any(u.level == GroundingLevel.NOT_VERIFIABLE for u in grounding.units)

        parts = [(s.rules_weight, passed), (s.provenance_weight, provenance)]
        if ratio is not None:
            parts.append((s.grounding_weight, ratio))
        score = 100 * sum(w * v for w, v in parts) / sum(w for w, _ in parts)

        limits = []
        if any(i.severity == Severity.ERROR for issues in failed.values() for i in issues):
            limits.append((s.error_cap, "a rule reported an error"))
        if ratio is not None and ratio < s.low_grounding:
            limits.append((s.low_grounding_cap, "little of the text is at the cited position"))
        if not verified:
            limits.append((s.unverified_cap, "not verified against the PDF"))
        limits += [(s.issue_caps[i.code], i.code) for issues in failed.values() for i in issues
                   if i.code in s.issue_caps]
        caps = list(dict.fromkeys(reason for limit, reason in limits if score > limit))
        score = min([score] + [limit for limit, _ in limits])
        return SectionConfidence(score=round(score, 1), rules=round(passed, 3),
                                 grounding=None if ratio is None else round(ratio, 3),
                                 provenance=provenance, verified=verified, caps=caps)

    def resume(self, sections: Dict[str, ValidatedSection], coverage: Optional[float]) -> Optional[ResumeConfidence]:
        s = self._settings
        scored = {n: v.confidence for n, v in sections.items() if v.confidence}
        if not scored:
            return None
        weights = {n: s.section_weights.get(n, s.other_section_weight) for n in scored}
        mean = sum(c.score * weights[n] for n, c in scored.items()) / sum(weights.values())
        critical = [c.score for n, c in scored.items() if n in s.critical_sections]
        lowest = min(critical) if critical else None
        score = mean if lowest is None else s.mean_share * mean + (1 - s.mean_share) * lowest
        if coverage is not None and coverage < s.min_coverage:
            score *= coverage / s.min_coverage
        return ResumeConfidence(score=round(score, 1), verified=all(c.verified for c in scored.values()),
                                weighted_mean=round(mean, 1), lowest_critical=lowest,
                                coverage=None if coverage is None else round(coverage, 3))
