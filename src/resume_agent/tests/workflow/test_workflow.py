"""Phase 4c: routing, score changes and the command, with a fake model."""
import json

import pytest

pytest.importorskip("langgraph")

from resume_agent.llm import LlmError, LlmFailure
from resume_agent.llm.fake import FakeLlmClient
from resume_agent.model.validation import ReviewOutcome, Status
from resume_agent.tests.validator.helpers import TEMPLATE_CASES, EXAMPLE_DOMAIN_CASES, SCHOOL_IN_HEADER_CASES, CASES, SCANNED, pdf, with_data
from resume_agent.tests.validator.review.faults import CASE, merge_jobs, swallow_education
from resume_agent.validator.review import MergedJobsTask
from resume_agent.workflow import cli
from resume_agent.workflow.factory import build_workflow


class BrokenParser:
    """Stands in for a parser that made a particular mistake."""

    def __init__(self, fault):
        self._fault = fault

    def parse(self, path):
        return with_data(CASE, self._fault)


def run(fault, *replies):
    fake = FakeLlmClient(*replies)
    report = build_workflow(fake, parser=BrokenParser(fault) if fault else None).run(pdf(CASE))
    return report, fake


def jobs(*ranges):
    return json.dumps({"jobs": [{"first": a, "last": b} for a, b in ranges]})


@pytest.fixture(scope="module")
def merged():
    """(the report before any answer, the finding) for the merged-jobs fault."""
    report, _ = run(merge_jobs, LlmError(LlmFailure.TIMEOUT, "x"))
    finding, = MergedJobsTask().find(report.sections)
    return report, finding


@pytest.mark.parametrize("case", [c for c in CASES if c not in SCANNED])
def test_clean_resumes_skip_the_model(case):
    fake = FakeLlmClient()
    report = build_workflow(fake).run(pdf(case))
    assert not fake.requests and not report.reviews
    if case in EXAMPLE_DOMAIN_CASES + SCHOOL_IN_HEADER_CASES + TEMPLATE_CASES:  # a warning alone is nothing to ask a model about
        assert report.status == Status.VALID_WITH_WARNINGS
        return
    assert report.status == Status.VALID and report.confidence.score == 100


def test_scores_follow_the_outcome(merged):
    unanswered, finding = merged
    n, cut = len(finding.lines), finding.candidates[1] - 1
    agreed, _ = run(merge_jobs, jobs((1, n)))
    split, _ = run(merge_jobs, jobs((1, cut), (cut + 1, n)))

    def score(report):
        return report.section("work_experience").confidence.score

    before = score(agreed) if score(agreed) > 95 else score(agreed) - 5
    assert agreed.reviews[0].outcome == ReviewOutcome.UNCHANGED and score(agreed) >= before
    assert split.reviews[0].outcome == ReviewOutcome.PROPOSED and score(split) == pytest.approx(before - 15)
    assert unanswered.reviews[0].outcome == ReviewOutcome.FAILED and score(unanswered) == min(before, 50)
    assert unanswered.confidence.score < split.confidence.score < agreed.confidence.score
    assert split.status == unanswered.status == Status.NEEDS_REVIEW
    assert split.section("education").confidence == agreed.section("education").confidence


def test_a_heading_proposal_keeps_the_jobs_apart():
    with_job_count = len(with_data(CASE, swallow_education).data["work_experience"])
    report, _ = run(swallow_education, json.dumps({"starts_at": 29, "section": "education"}))
    result, = report.reviews
    kept = [b for b in result.proposal if b.section == "work_experience"]
    assert result.outcome == ReviewOutcome.PROPOSED and len(kept) == with_job_count > 1
    assert all(b.dates for b in kept) and result.proposal[-1].section == "education"


def test_the_command_reports_and_sets_the_exit_code(capsys):
    assert cli.main([str(pdf(CASE))]) == 1  # 1: warnings (the sample's "@example.com" address)
    assert "model review: not needed" in capsys.readouterr().out
    assert cli.main(["no-such.pdf"]) == 2
