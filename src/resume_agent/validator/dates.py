"""Reading the date text of an entry. Deliberately separate from the parser's date code, so that
recomputing a figure is an independent check of it."""
import re
from typing import Optional

from pydantic import BaseModel

_MONTHS = "janfebmaraprmayjunjulaugsepoctnovdec"
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_POINT = (rf"(?:{_MONTH}\s*['’]?\s*\d{{2,4}}|(?:19|20)\d\d\s*[/.]\s*\d{{1,2}}|\d{{1,2}}[/.-](?:19|20)\d\d"
          r"|(?:19|20)\d\d|present|current|now|till date|to date)")
_RANGE = re.compile(rf"(?P<start>{_POINT})\s*(?:-|–|—|\bto\b|\btill\b|\buntil\b)\s*(?P<end>{_POINT})", re.I)
_SINGLE = re.compile(_POINT, re.I)
_ONGOING = ("present", "current", "now", "till date", "to date")


class Point(BaseModel):
    month: Optional[int] = None  # year * 12 + month - 1; None for "present"
    has_month: bool = True


class Period(BaseModel):
    start: Point
    end: Point
    single: bool = False  # only one date was written

    @property
    def ongoing(self) -> bool:
        return self.end.month is None


class PeriodReader:
    def read(self, text: Optional[str]) -> Optional[Period]:
        """The period written in an entry's ``dates``, or None when it cannot be read."""
        text = (text or "").strip()
        match = _RANGE.search(text)
        if match:
            start, end = self._point(match["start"]), self._point(match["end"])
            return Period(start=start, end=end) if start.month is not None else None
        if _SINGLE.fullmatch(text):
            point = self._point(text)
            return Period(start=point, end=point, single=True) if point.month is not None else None
        return None
    def find_range(self, text: str) -> Optional[str]:
        """The date range written inside a line, as it is written."""
        match = _RANGE.search(text or "")
        return match.group(0) if match else None

    @staticmethod
    def _point(text: str) -> Point:
        t = text.lower().strip()
        if t in _ONGOING:
            return Point()
        year = int(re.search(r"\d+$", t).group())
        if year < 100:
            year += 2000 if year < 70 else 1900
        year_first = re.match(r"((?:19|20)\d\d)\s*[/.]\s*(\d{1,2})$", t)
        if year_first:
            year, month = int(year_first[1]), int(year_first[2])
        elif t[:3].isalpha():
            month = _MONTHS.index(t[:3]) // 3 + 1
        else:
            number = re.match(r"(\d{1,2})[/.-](?:19|20)\d\d$", t)
            if not number:
                return Point(month=year * 12, has_month=False)
            month = int(number[1])
        if not 1 <= month <= 12:
            return Point(month=year * 12, has_month=False)
        return Point(month=year * 12 + month - 1)
