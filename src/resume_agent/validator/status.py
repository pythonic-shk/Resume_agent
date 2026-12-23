"""How issues turn into a status. Kept in one class so the policy can change without touching a rule."""
from typing import Iterable

from resume_agent.model.validation import Issue, Severity, Status, ValidatedSection


class StatusPolicy:
    def section(self, issues: Iterable[Issue]) -> Status:
        severities = {i.severity for i in issues}
        if Severity.ERROR in severities:
            return Status.NEEDS_REVIEW
        if Severity.WARNING in severities:
            return Status.VALID_WITH_WARNINGS
        return Status.VALID

    def resume(self, sections: Iterable[ValidatedSection], issues: Iterable[Issue]) -> Status:
        if any(i.severity == Severity.ERROR for i in issues):  # the JSON itself is broken
            return Status.REJECTED
        statuses = {s.status for s in sections}
        if any(i.severity == Severity.WARNING for i in issues):
            statuses.add(Status.VALID_WITH_WARNINGS)
        if Status.NEEDS_REVIEW in statuses:
            return Status.NEEDS_REVIEW
        if Status.VALID_WITH_WARNINGS in statuses:
            return Status.VALID_WITH_WARNINGS
        return Status.VALID
