"""Validating one section: ground it, run the rules, give a verdict."""
from typing import Any, Optional, Sequence

from resume_agent.model.resume import Resume
from resume_agent.model.validation import Issue, ValidatedSection
from resume_agent.validator.adapters import AdapterRegistry
from resume_agent.validator.confidence import ConfidenceScorer
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.grounding import GroundingChecker
from resume_agent.validator.rules import SectionContext, SectionRule
from resume_agent.validator.source_text import SourceTextProvider
from resume_agent.validator.status import StatusPolicy


class SectionValidator:
    def __init__(self, settings: ValidatorSettings, adapters: AdapterRegistry, rules: Sequence[SectionRule],
                 policy: StatusPolicy, scorer: Optional[ConfidenceScorer] = None):
        self._settings, self._adapters, self._rules, self._policy = settings, adapters, list(rules), policy
        self._scorer = scorer or ConfidenceScorer(settings)

    def validate(self, name: str, value: Any, resume: Resume, checker: GroundingChecker,
                 provider: SourceTextProvider) -> ValidatedSection:
        adapter = self._adapters.for_section(name)
        grounding = checker.check(adapter.pools(value, resume))
        ctx = SectionContext(name=name, value=value, resume=resume, holders=adapter.holders(value),
                             grounding=grounding, provider=provider, settings=self._settings)
        applied = [rule for rule in self._rules if rule.applies_to(name)]
        found = [rule.check(ctx) for rule in applied]
        issues = [issue for reported in found for issue in reported]
        confidence = self._scorer.section(name, applied, {n: r for n, r in enumerate(found) if r},
                                          grounding, resume.warnings)
        return ValidatedSection(name=name, value=value, status=self._policy.section(issues),
                                issues=issues, grounding=grounding, confidence=confidence)
