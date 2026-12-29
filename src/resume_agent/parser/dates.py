"""Dates, and how long someone has worked."""
import re
from typing import List, Optional, Sequence

from resume_agent.model.sections import Entry, TotalExperience
from resume_agent.parser.clock import Clock
from resume_agent.parser.config import Vocabulary


class DateParser:
    def __init__(self, vocab: Vocabulary, clock: Clock):
        self._vocab, self._clock = vocab, clock

    def date_range(self, line: str):
        """A date range on a job/degree header line. Ranges quoted inside bullets or
        sentences ("migrated 2015-2018 data") are ignored."""
        if line[:1] and self._vocab.bullet.match(line[:1]):
            return None
        if len(line.split()) <= 15:
            return self._vocab.date_range.search(line)
        return self._right_aligned_range(line)

    def _right_aligned_range(self, line: str):
        """A long title line is still a header when the date range is all of its last column."""
        _, column, last = line.rpartition(" | ")
        match = self._vocab.date_range.search(line, len(line) - len(last)) if column else None
        return match if match and match.group(0) == last.strip() else None

    def job_date(self, line: str):
        """A date range, or a single month/year right-aligned on a title line."""
        single = re.search(rf"\|\s*(?P<only>{self._vocab.date})$", line, re.I)
        return (self._vocab.leading_date.match(line) or self.date_range(line)
                or (single if len(line.split()) <= 15 else None))

    def to_month(self, text: str):
        """'Mar 2020', "Mar'20", '03/2020', '2020' -> (month index, has_month)."""
        today = self._clock.today()
        t = text.lower()
        if t in ("present", "current", "now", "till date", "date"):
            return today.year * 12 + today.month - 1, True
        year = int(re.search(r"\d+$", t).group())
        if year < 100:
            year += 2000 if year <= today.year % 100 else 1900
        year_first = re.match(r"((?:19|20)\d\d)\s*[/.]\s*(\d{1,2})$", t)
        if year_first:
            return int(year_first[1]) * 12 + int(year_first[2]) - 1, True
        name = re.search(self._vocab.month, t)
        number = re.match(r"(\d{1,2})[/.-](?:19|20)\d{2}$", t)
        if name:
            month = "janfebmaraprmayjunjulaugsepoctnovdec".index(name.group()[:3]) // 3 + 1
        elif number and 1 <= int(number.group(1)) <= 12:
            month = int(number.group(1))
        else:
            return year * 12, False
        return year * 12 + month - 1, True


class ExperienceCalculator:
    def __init__(self, dates: DateParser, vocab: Vocabulary, clock: Clock):
        self._dates, self._vocab, self._clock = dates, vocab, clock

    @staticmethod
    def union_months(spans) -> int:
        months, covered = 0, 0
        for start, end in sorted(spans):
            months += max(0, end - max(start, covered))
            covered = max(covered, end)
        return months

    def latest_job(self, jobs: Sequence[Entry]) -> Optional[Entry]:
        """The job with the latest end date, or None."""
        def end_of(job):
            m = self._vocab.date_range.search(job.dates or "")
            try:
                return self._dates.to_month(m["end"] if m else job.dates)[0]
            except (AttributeError, TypeError, ValueError):
                return 0  # no readable date

        real = [j for j in jobs if j.type != "highlights"]
        return max(real, key=end_of) if real else None

    def total(self, jobs: Sequence[Entry]) -> Optional[TotalExperience]:
        """Months covered by the work history. Overlapping jobs count once and gaps between jobs
        are not counted. A job with only a start date counts as one month; when it is the newest
        job it may well be ongoing, so the total for that case is reported too, as
        months_if_latest_ongoing."""
        today = self._clock.today()
        now = today.year * 12 + today.month - 1
        spans, singles, approximate = [], [], False
        for job in jobs:
            if job.type == "highlights":
                continue
            text = job.dates or ""
            m = self._vocab.date_range.search(text)
            if not m and not re.fullmatch(self._vocab.date, text, re.I):
                approximate = True  # a job without a readable date
                continue
            approximate |= not m  # one date: counted as that month/year only
            first, last = (m["start"], m["end"]) if m else (text, text)
            (start, sm), (end, em) = self._dates.to_month(first), self._dates.to_month(last)
            approximate |= not (sm and em)  # year-only dates
            end = min(end + 1 if em else end, now + 1)  # end month is included
            if end > start:
                (spans if m else singles).append((start, end))
        if not spans and not singles:
            return None
        months = self.union_months(spans + singles)
        result = TotalExperience(months=months, years=round(months / 12, 1),
                                 text=f"{months // 12} years {months % 12} months",
                                 approximate=approximate)
        if singles:
            newest = max(singles)
            if newest[0] >= max((e for _, e in spans), default=0) and newest[1] < now + 1:
                others = spans + [x for x in singles if x != newest]
                result.months_if_latest_ongoing = self.union_months(others + [(newest[0], now + 1)])
        return result
