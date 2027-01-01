"""Phase 2: the added rules and the confidence score."""
import datetime

import pytest

from resume_agent.model.resume import RawResume
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.factory import build_validator

from resume_agent.tests.validator.helpers import TEMPLATE_CASES, EXAMPLE_DOMAIN_CASES, SCHOOL_IN_HEADER_CASES, CASES, SCANNED, FakeSource, parsed, pdf, ref, with_data

SETTINGS = ValidatorSettings(as_of=datetime.date(2026, 12, 15))
REF = ref().model_dump()


def run(case, change=None):
    raw = with_data(case, change) if change else parsed(case)
    return build_validator(SETTINGS).validate(raw, pdf(case))


def fake(data, text):
    base = {"profile": {"name": "Ann Lee", "details": [], "source_reference": [REF]},
            "contact": {"emails": [], "phones": [], "links": [], "source_reference": [REF]}, "warnings": []}
    base.update(data)
    validator = build_validator(SETTINGS, provider_factory=lambda path: FakeSource(text))
    return validator.validate(RawResume(source_file="x.pdf", data=base))


def codes(report):
    return {i.code for i in report.all_issues()}


def job(dates, *lines):
    return {"dates": dates, "lines": list(lines), "source_reference": [REF]}


@pytest.mark.parametrize("case", [c for c in CASES if c not in SCANNED])
def test_a_correct_parse_scores_high(case):
    rep = run(case)
    lowest = 85 if case in EXAMPLE_DOMAIN_CASES + SCHOOL_IN_HEADER_CASES else 95  # one section capped at 75
    lowest = 75 if case in TEMPLATE_CASES else lowest  # template content caps the whole resume
    assert rep.confidence.verified and rep.confidence.score >= lowest, rep.confidence
    assert rep.confidence.coverage >= 0.95


@pytest.mark.parametrize("case", sorted(SCANNED))
def test_a_scan_is_capped_and_marked_unverified(case):
    rep = run(case)
    assert rep.confidence.score <= 50 and not rep.confidence.verified
    assert all(s.confidence.score <= 50 for s in rep.sections.values())


def test_an_invented_skill_lowers_only_the_affected_scores():
    good, bad = run("two-column"), run("two-column", lambda d: d["skills"]["items"].append("Rust"))
    assert bad.section("skills").confidence.score <= 60
    assert bad.section("education").confidence == good.section("education").confidence
    assert bad.confidence.score < good.confidence.score


def test_a_wrong_total_experience_is_caught():
    rep = run("two-column", lambda d: d["profile"]["total_experience"].update(months=200))
    assert "EXPERIENCE_MISMATCH" in codes(rep)


def test_an_old_parse_with_an_ongoing_job_is_not_a_mismatch():
    later = ValidatorSettings(as_of=datetime.date(2028, 3, 1))
    rep = build_validator(later).validate(parsed("two-column"), pdf("two-column"))
    assert "EXPERIENCE_MISMATCH" not in codes(rep)


def test_a_dropped_section_is_noticed():
    rep = run("two-column", lambda d: d.pop("work_experience"))
    assert "PAGE_TEXT_UNASSIGNED" in codes(rep) and rep.confidence.coverage < 0.9
    assert rep.confidence.score < run("two-column").confidence.score


@pytest.mark.parametrize("data,text,code", [
    ({"work_experience": [job("May 2022 - Jan 2020")]}, "May 2022 Jan 2020", "DATE_ORDER"),
    ({"work_experience": [job("May 2030 - Present")]}, "May 2030 Present", "DATE_IN_FUTURE"),
    ({"contact": {"emails": ["ann.example.com"], "source_reference": [REF]}}, "ann example com", "EMAIL_FORMAT"),
    ({"contact": {"phones": ["12345"], "source_reference": [REF]}}, "12345", "PHONE_FORMAT"),
    ({"contact": {"links": ["my page"], "source_reference": [REF]}}, "my page", "LINK_FORMAT"),
    ({"profile": {"name": "Ann Lee", "title": "ann@lee.com", "source_reference": [REF]}},
     "Ann Lee ann lee com", "TITLE_SUSPECT"),
    ({"skills": {"items": ["ann@lee.com"], "source_reference": [REF]}}, "ann lee com", "LEAKED_CONTACT"),
])
def test_each_rule_reports_its_fault(data, text, code):
    assert code in codes(fake(data, text + " Ann Lee"))


def test_a_line_copied_into_another_job_is_reported():
    line = "Built the billing service and moved all customers onto it"
    rep = fake({"work_experience": [job("2019 - 2020", line), job("2021 - 2022", line)]}, f"{line} {line}")
    assert "REPEATED_LINE" in codes(rep)


def test_an_unknown_heading_scores_lower_on_provenance():
    rep = fake({"other: Hobbies": {"items": ["chess"], "source_reference": [REF]}}, "Ann Lee chess")
    assert rep.section("other: Hobbies").confidence.provenance == 0.4


def test_the_score_is_repeatable_and_absent_when_rejected():
    assert run("cv1").confidence == run("cv1").confidence
    assert run("cv1", lambda d: d.update(nonsense=1)).confidence is None
