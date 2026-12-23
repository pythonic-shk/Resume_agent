"""ResumeValidator: runs every section through the validator and assembles the report.
It holds no rules of its own."""
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence, Tuple

from pydantic import ValidationError

from resume_agent.model.resume import OTHER_PREFIX, RawResume, Resume
from resume_agent.model.validation import Issue, Severity, Status, ValidatedSection, ValidationReport
from resume_agent.validator.confidence import ConfidenceScorer
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.grounding import GroundingChecker
from resume_agent.validator.normalizer import TextNormalizer
from resume_agent.validator.rules import ResumeRule
from resume_agent.validator.section_validator import SectionValidator
from resume_agent.validator.source_text import SourceTextProvider
from resume_agent.validator.status import StatusPolicy

ProviderFactory = Callable[[Path], SourceTextProvider]
NOT_SECTIONS = ("warnings", "others")


class ResumeValidator:
    def __init__(self, settings: ValidatorSettings, normalizer: TextNormalizer, provider_factory: ProviderFactory,
                 sections: SectionValidator, policy: StatusPolicy, resume_rules: Sequence[ResumeRule] = (),
                 scorer: Optional[ConfidenceScorer] = None):
        self._settings, self._normalizer, self._provider_factory = settings, normalizer, provider_factory
        self._sections, self._policy = sections, policy
        self._resume_rules, self._scorer = list(resume_rules), scorer or ConfidenceScorer(settings)

    def validate(self, raw: RawResume, pdf_path=None) -> ValidationReport:
        """Check parsed JSON against the schema and against the PDF it came from.

        ``pdf_path`` defaults to the file the parser read (``raw.source_file``).
        """
        versions = {"grounding": self._settings.grounding_version,
                    "confidence": self._settings.confidence_version}
        evaluation = raw.evaluation or raw.evaluate()
        if not evaluation.valid:  # cannot be typed, so nothing more can be checked
            issues = [Issue(code="SCHEMA_INVALID", severity=Severity.ERROR, location=i.location,
                            message=i.message, evidence={"kind": i.kind}) for i in evaluation.issues]
            return ValidationReport(source_file=raw.source_file, status=Status.REJECTED, issues=issues,
                                    versions=versions)
        resume = raw.resume()
        with self._provider_factory(Path(pdf_path or raw.source_file)) as provider:
            checker = GroundingChecker(self._settings, self._normalizer, provider)
            sections: Dict[str, ValidatedSection] = {}
            for name, value in self._sections_of(resume):
                sections[name] = self._sections.validate(name, value, resume, checker, provider)
            refs = [r for s in sections.values() for r in self._references(s.value)]
            coverage = provider.coverage(refs)
        issues = [i for rule in self._resume_rules for i in rule.check(coverage, self._settings)]
        return ValidationReport(source_file=raw.source_file, status=self._policy.resume(sections.values(), issues),
                                sections=sections, issues=issues, versions=versions,
                                confidence=self._scorer.resume(sections, coverage))

    @staticmethod
    def _references(value):
        return [r for holder in (value if isinstance(value, list) else [value]) for r in holder.source_reference]

    @staticmethod
    def _sections_of(resume: Resume):
        """(name, typed value) for every section that is present, in the order of the model."""
        for name in Resume.model_fields:
            value = getattr(resume, name)
            if value is not None and name not in NOT_SECTIONS:
                yield name, value
        for heading, value in resume.others.items():
            yield OTHER_PREFIX + heading, value
