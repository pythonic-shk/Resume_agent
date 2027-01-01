"""The composition root of the validator: the only place that picks concrete classes."""
from resume_agent.validator.rules.integrity import default_document_rules
from typing import Optional, Sequence

from resume_agent.validator.adapters import AdapterRegistry
from resume_agent.validator.confidence import ConfidenceScorer
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.normalizer import TextNormalizer
from resume_agent.validator.pipeline import ProviderFactory, ResumeValidator
from resume_agent.validator.rules import SectionRule, default_resume_rules, default_section_rules
from resume_agent.validator.section_validator import SectionValidator
from resume_agent.validator.source_text import PdfSourceTextProvider
from resume_agent.validator.status import StatusPolicy


def build_validator(settings: Optional[ValidatorSettings] = None, rules: Optional[Sequence[SectionRule]] = None,
                    provider_factory: Optional[ProviderFactory] = None) -> ResumeValidator:
    settings = settings or ValidatorSettings()
    normalizer, policy = TextNormalizer(), StatusPolicy()
    provider_factory = provider_factory or (lambda path: PdfSourceTextProvider(path, settings, normalizer))
    scorer = ConfidenceScorer(settings)
    sections = SectionValidator(settings, AdapterRegistry(), rules if rules is not None else default_section_rules(),
                                policy, scorer)
    return ResumeValidator(settings, normalizer, provider_factory, sections, policy, default_resume_rules(), scorer, default_document_rules())
