"""Runs the tasks against a validation report. Never changes the parsed resume."""
from typing import List, Sequence

from resume_agent.llm import LlmClient, LlmError, LlmFailure
from resume_agent.model.validation import ReviewOutcome, ReviewResult, Status, ValidationReport
from resume_agent.validator.review.base import Finding, ReviewRejected, ReviewTask


class Reviewer:
    def __init__(self, tasks: Sequence[ReviewTask], client: LlmClient, max_calls: int = 4):
        self._tasks, self._client, self._max_calls = list(tasks), client, max_calls

    def needed(self, report: ValidationReport) -> bool:
        """Whether there is anything to ask a model about."""
        return report.status != Status.REJECTED and any(task.find(report.sections) for task in self._tasks)

    def review(self, report: ValidationReport) -> ValidationReport:
        """A copy of the report with ``reviews`` filled. Anything but "nothing is wrong" leaves
        the section and the resume at ``needs_review``."""
        if report.status == Status.REJECTED or any(i.code == "HIDDEN_TEXT" for i in report.issues):
            return report  # hidden text may be planted instructions: do not send any of it to a model
        results, calls, down = [], 0, ""
        for task in self._tasks:
            for finding in task.find(report.sections):
                if any(r.outcome == ReviewOutcome.PROPOSED and r.section == finding.section for r in results):
                    continue  # its lines are about to be regrouped: a second proposal would conflict
                if down or calls >= self._max_calls:
                    results.append(self._result(task, finding, ReviewOutcome.FAILED,
                                                down or f"limit of {self._max_calls} calls reached"))
                    continue
                try:
                    request = task.request(finding)
                    calls += 1
                    proposal = task.verify(finding, self._client.complete(request))
                except ReviewRejected as error:
                    results.append(self._result(task, finding, ReviewOutcome.REJECTED, str(error)))
                except LlmError as error:
                    if error.failure == LlmFailure.UNAVAILABLE:
                        down = str(error)  # no point asking again
                    kind = (ReviewOutcome.REJECTED if error.failure == LlmFailure.BAD_REPLY
                            else ReviewOutcome.FAILED)
                    results.append(self._result(task, finding, kind, str(error)))
                else:
                    outcome = ReviewOutcome.PROPOSED if proposal else ReviewOutcome.UNCHANGED
                    results.append(self._result(task, finding, outcome, "", proposal))
        return self._apply(report, results)

    @staticmethod
    def _result(task: ReviewTask, finding: Finding, outcome, message, proposal=()) -> ReviewResult:
        return ReviewResult(task=task.name, section=finding.section, location=finding.location,
                            outcome=outcome, message=message, proposal=list(proposal))

    @staticmethod
    def _apply(report: ValidationReport, results: List[ReviewResult]) -> ValidationReport:
        flagged = {r.section for r in results if r.outcome != ReviewOutcome.UNCHANGED}
        sections = {name: section.model_copy(update={"status": Status.NEEDS_REVIEW}) if name in flagged else section
                    for name, section in report.sections.items()}
        status = Status.NEEDS_REVIEW if flagged else report.status
        return report.model_copy(update={"sections": sections, "status": status, "reviews": results})
