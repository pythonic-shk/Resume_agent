"""Rules and the status policy, on a fake PDF."""
from resume_agent.model.sections import Entry, ListSection
from resume_agent.model.validation import Issue, Severity, Status, ValidatedSection
from resume_agent.validator.adapters import AdapterRegistry
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.factory import build_validator
from resume_agent.validator.grounding import GroundingChecker
from resume_agent.validator.normalizer import TextNormalizer
from resume_agent.validator.rules import default_section_rules
from resume_agent.validator.section_validator import SectionValidator
from resume_agent.validator.status import StatusPolicy
from resume_agent.model.resume import Resume
from resume_agent.model.sections import Contact, Profile, SkillsSection

from resume_agent.tests.validator.helpers import FakeSource, ref


def run(section, source, name="skills"):
    settings = ValidatorSettings()
    resume = Resume(profile=Profile(), contact=Contact())
    validator = SectionValidator(settings, AdapterRegistry(), default_section_rules(), StatusPolicy())
    return validator.validate(name, section, resume, GroundingChecker(settings, TextNormalizer(), source), source)


def codes(result):
    return sorted(i.code for i in result.issues)


def test_a_clean_section_is_valid():
    result = run(SkillsSection(items=["Python"], source_reference=[ref()]), FakeSource("Python"))
    assert result.status == Status.VALID and result.issues == []


def test_missing_source_reference_is_an_error():
    result = run(SkillsSection(items=["Python"]), FakeSource("Python"))
    assert "REF_MISSING" in codes(result) and result.status == Status.NEEDS_REVIEW


def test_every_entry_needs_its_own_reference():
    entries = [Entry(dates="2020", lines=["Python"], source_reference=[ref()]), Entry(dates="2021", lines=["Go"])]
    result = run(entries, FakeSource("Python Go"), name="work_experience")
    missing = [i for i in result.issues if i.code == "REF_MISSING"]
    assert [i.location for i in missing] == ["entry 1"]


def test_page_that_does_not_exist_is_an_error():
    result = run(SkillsSection(items=["Python"], source_reference=[ref(page=3)]), FakeSource("Python", pages=1))
    assert "REF_PAGE_INVALID" in codes(result)


def test_box_outside_the_page_is_an_error():
    bad = SkillsSection(items=["Python"], source_reference=[ref(bbox=(10, 10, 900, 30))])
    assert "REF_BBOX_OUT_OF_PAGE" in codes(run(bad, FakeSource("Python", size=(600, 800))))


def test_unknown_block_is_only_a_warning():
    result = run(SkillsSection(items=["Python"], source_reference=[ref(block=7)]), FakeSource("Python"))
    assert codes(result) == ["REF_ID_NOT_FOUND"] and result.status == Status.VALID_WITH_WARNINGS


def test_ungrounded_text_is_an_error_with_evidence():
    result = run(SkillsSection(items=["Rust"], source_reference=[ref()]), FakeSource("Python"))
    issue = next(i for i in result.issues if i.code == "GROUND_UNGROUNDED")
    assert issue.severity == Severity.ERROR and issue.evidence["missing"] == ["rust"]


def test_a_scan_is_unverified_not_valid():
    result = run(SkillsSection(items=["Python"], source_reference=[ref()]), FakeSource("x", scanned=True))
    assert codes(result) == ["GROUND_NOT_VERIFIABLE"] and result.status == Status.VALID_WITH_WARNINGS


def test_how_a_scan_is_treated_is_a_setting():
    from resume_agent.validator.rules import GroundingRule
    settings = ValidatorSettings(unverifiable_severity=Severity.INFO)
    validator = SectionValidator(settings, AdapterRegistry(), [GroundingRule()], StatusPolicy())
    source = FakeSource("x", scanned=True)
    result = validator.validate("skills", SkillsSection(items=["Python"], source_reference=[ref()]),
                                Resume(profile=Profile(), contact=Contact()),
                                GroundingChecker(settings, TextNormalizer(), source), source)
    assert result.status == Status.VALID


def test_status_policy():
    policy = StatusPolicy()
    issue = lambda s: Issue(code="X", severity=s, message="m")
    assert policy.section([]) == Status.VALID
    assert policy.section([issue(Severity.INFO)]) == Status.VALID
    assert policy.section([issue(Severity.WARNING)]) == Status.VALID_WITH_WARNINGS
    assert policy.section([issue(Severity.WARNING), issue(Severity.ERROR)]) == Status.NEEDS_REVIEW
    section = lambda s: ValidatedSection(name="n", value=None, status=s)
    assert policy.resume([section(Status.VALID), section(Status.NEEDS_REVIEW)], []) == Status.NEEDS_REVIEW
    assert policy.resume([section(Status.VALID)], [issue(Severity.ERROR)]) == Status.REJECTED


def test_a_rule_can_be_added_without_changing_anything_else():
    """Open/closed: a new rule is a new class passed to the factory."""
    from resume_agent.validator.rules import SectionRule

    class NoEmptySections(SectionRule):
        code = "EMPTY_SECTION"

        def check(self, ctx):
            return [Issue(code=self.code, severity=Severity.WARNING, section=ctx.name, message="empty")] \
                if not ctx.value.items else []

    settings = ValidatorSettings()
    validator = SectionValidator(settings, AdapterRegistry(), [NoEmptySections()], StatusPolicy())
    source = FakeSource("")
    result = validator.validate("skills", SkillsSection(), Resume(profile=Profile(), contact=Contact()),
                                GroundingChecker(settings, TextNormalizer(), source), source)
    assert codes(result) == ["EMPTY_SECTION"]
