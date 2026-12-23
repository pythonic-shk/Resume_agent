"""Phase 4b: what gets flagged, and what answers are accepted."""
import json

import pytest

from resume_agent.llm import LlmError, LlmFailure, LlmSettings
from resume_agent.llm.factory import build_llm_client, register_provider
from resume_agent.llm.fake import FakeLlmClient
from resume_agent.model.validation import ReviewOutcome, Status
from resume_agent.tests.validator.helpers import CASES, SCANNED
from resume_agent.tests.validator.review.faults import catalog, merge_jobs, report_for, swallow_education
from resume_agent.validator.review import MergedJobsTask, MisplacedHeadingTask, Reviewer, build_reviewer


def review(report, *replies):
    fake = FakeLlmClient(*replies)
    return build_reviewer(fake, catalog=catalog()).review(report), fake


def review_heading(report, *replies):
    return Reviewer([MisplacedHeadingTask(catalog())], FakeLlmClient(*replies)).review(report)


def jobs(*ranges):
    return json.dumps({"jobs": [{"first": a, "last": b} for a, b in ranges]})


def heading(line, section):
    return json.dumps({"starts_at": line, "section": section})


@pytest.fixture(scope="module")
def merged():
    report = report_for(merge_jobs)
    finding, = MergedJobsTask().find(report.sections)
    return report, finding


@pytest.fixture(scope="module")
def swallowed():
    report = report_for(swallow_education)
    finding, = MisplacedHeadingTask(catalog()).find(report.sections)
    return report, finding


@pytest.mark.parametrize("case", [c for c in CASES if c not in SCANNED])
def test_a_clean_resume_never_calls_the_model(case):
    report = report_for(case=case)
    out, fake = review(report)
    assert not fake.requests and out.reviews == [] and out.status == report.status


def split_of(finding):
    second_date = finding.candidates[1]
    start = second_date - 1 if "|" not in finding.lines[second_date - 1] else second_date
    return start, len(finding.lines)


def test_merged_jobs_are_split_without_new_text(merged):
    report, finding = merged
    start, end = split_of(finding)
    out, fake = review(report, jobs((1, start - 1), (start, end)))
    result, = out.reviews
    assert result.outcome == ReviewOutcome.PROPOSED and out.status == Status.NEEDS_REVIEW
    assert [line for b in result.proposal for line in b.lines] == finding.lines
    assert all(b.dates for b in result.proposal) and out.section("work_experience").status == Status.NEEDS_REVIEW
    assert out.section("work_experience").value == report.section("work_experience").value
    assert report.reviews == [] and f"{end}: " in fake.requests[0].prompt


@pytest.mark.parametrize("make", [
    lambda s, n: jobs((1, s - 1)),                      # lines lost
    lambda s, n: jobs((1, s), (s, n)),                  # a line used twice
    lambda s, n: jobs((s, n), (1, s - 1)),              # reordered
    lambda s, n: jobs((1, n + 3)),                      # invented lines
    lambda s, n: jobs((1, 2), (3, 4), (5, n)),          # a job without a date
    lambda s, n: "I think these are two jobs.",
])
def test_bad_splits_are_rejected(merged, make):
    report, finding = merged
    out, _ = review(report, make(*split_of(finding)))
    assert out.reviews[0].outcome == ReviewOutcome.REJECTED and not out.reviews[0].proposal
    assert out.status == Status.NEEDS_REVIEW


def test_one_job_means_nothing_changes(merged):
    report, finding = merged
    out, _ = review(report, jobs((1, len(finding.lines))))
    assert out.reviews[0].outcome == ReviewOutcome.UNCHANGED and out.status == report.status


def test_a_swallowed_section_is_proposed(swallowed):
    report, finding = swallowed
    out, fake = review(report, heading(finding.candidates[0], "education"))
    assert len(fake.requests) == 1  # merged_jobs does not also ask about the same lines
    last = out.reviews[0].proposal[-1]
    assert out.reviews[0].outcome == ReviewOutcome.PROPOSED and last.section == "education"
    assert last.lines == finding.lines[finding.candidates[0]:]


@pytest.mark.parametrize("line,section", [(1, "education"), (0, "education"), (None, "none"),
                                          (None, "work_experience"), (None, "hobbies")])
def test_bad_heading_answers_are_rejected(swallowed, line, section):
    report, finding = swallowed
    line = finding.candidates[0] if line is None else line
    out = review_heading(report, heading(line, section))
    assert out.reviews[0].outcome == ReviewOutcome.REJECTED


@pytest.mark.parametrize("failure", [LlmFailure.TIMEOUT, LlmFailure.TRUNCATED, LlmFailure.UNAVAILABLE])
def test_no_answer_never_leaves_the_resume_valid(merged, failure):
    out, _ = review(merged[0], LlmError(failure, "x"))
    assert out.reviews[0].outcome == ReviewOutcome.FAILED and out.status == Status.NEEDS_REVIEW


def test_the_provider_can_be_extended():
    register_provider("fake", lambda settings: FakeLlmClient())
    assert isinstance(build_llm_client(LlmSettings(provider="fake")), FakeLlmClient)
    assert LlmSettings().model == "gemma4:e4b"
    with pytest.raises(ValueError):
        build_llm_client(LlmSettings(provider="nope"))


def test_known_limit_a_wrong_boundary_can_pass_the_checks(merged):
    """One date range per job does not prove the cut is on the right line. Hence: a proposal only."""
    report, finding = merged
    out, _ = review(report, jobs((1, 2), (3, len(finding.lines))))
    assert out.reviews[0].outcome == ReviewOutcome.PROPOSED
