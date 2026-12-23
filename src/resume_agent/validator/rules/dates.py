"""Rules about dates: are they plausible, and does the total experience follow from them?"""
import datetime
from typing import List, Optional

from ...model.validation import Issue, Severity
from ..config import ValidatorSettings
from ..dates import Period, PeriodReader
from .base import SectionContext, SectionRule


def current_month(settings: ValidatorSettings) -> int:
    today = settings.as_of or datetime.date.today()
    return today.year * 12 + today.month - 1


class DateOrderRule(SectionRule):
    ORDER, FUTURE = "DATE_ORDER", "DATE_IN_FUTURE"
    severity = Severity.WARNING  # often what the document itself says: flag it, do not guess

    def __init__(self, reader: Optional[PeriodReader] = None):
        self._reader = reader or PeriodReader()

    def applies_to(self, section_name: str) -> bool:
        return section_name in ("work_experience", "education", "research")

    def check(self, ctx: SectionContext) -> List[Issue]:
        issues: List[Issue] = []
        now = current_month(ctx.settings)
        for i, entry in enumerate(ctx.value):
            period = self._reader.read(entry.dates)
            if period is None:
                continue
            if not period.ongoing and period.end.month < period.start.month and period.end.has_month:
                issues.append(self._issue(ctx, self.ORDER, i, f"ends before it starts: {entry.dates}"))
            # a degree may well be expected in the future; a job cannot have started there
            if ctx.name != "education" and period.start.month > now:
                issues.append(self._issue(ctx, self.FUTURE, i, f"starts in the future: {entry.dates}"))
        return issues

    def _issue(self, ctx, code, i, message) -> Issue:
        return Issue(code=code, severity=self.severity, section=ctx.name, location=f"entry {i}", message=message)


class TotalExperienceRule(SectionRule):
    """Recomputes ``total_experience`` from the work entries: months covered, overlaps once.

    With an ongoing job the figure depends on the day the resume was parsed, so any month from
    that job's start up to today is accepted.
    """

    code = "EXPERIENCE_MISMATCH"
    severity = Severity.WARNING

    def __init__(self, reader: Optional[PeriodReader] = None):
        self._reader = reader or PeriodReader()

    def applies_to(self, section_name: str) -> bool:
        return section_name == "profile"

    def check(self, ctx: SectionContext) -> List[Issue]:
        stated = ctx.value.total_experience
        if stated is None:
            return []
        periods = [p for p in (self._reader.read(e.dates) for e in (ctx.resume.work_experience or [])
                               if e.type != "highlights") if p]
        if not periods:
            return []
        now = current_month(ctx.settings)
        ongoing = [p.start.month for p in periods if p.ongoing]
        candidates = range(min(max(ongoing), now), now + 1) if ongoing else [now]
        totals = [self._months(periods, m) for m in candidates]
        if min(abs(t - stated.months) for t in totals) <= ctx.settings.experience_tolerance_months:
            return []
        return [Issue(code=self.code, severity=self.severity, section=ctx.name, location="total_experience",
                      message=f"stated {stated.months} months, the work dates give {totals[-1]}",
                      evidence={"stated": stated.months, "recomputed": totals[-1]})]

    @staticmethod
    def _months(periods: List[Period], now: int) -> int:
        spans = []
        for p in periods:
            end_month, has_month = (now, True) if p.ongoing else (p.end.month, p.end.has_month)
            end = min(end_month + 1 if has_month else end_month, now + 1)  # the end month counts
            if end > p.start.month:
                spans.append((p.start.month, end))
        months = covered = 0
        for start, end in sorted(spans):
            months += max(0, end - max(start, covered))
            covered = max(covered, end)
        return months
