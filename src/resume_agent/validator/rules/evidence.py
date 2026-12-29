"""Rules that compare the output with evidence in the PDF: what is missing, misplaced or odd.

The code of each issue decides its score cap (``ValidatorSettings.issue_caps``). An error means
data was lost or misplaced (``needs_review``); a warning means one value is doubtful.
Nothing is flagged as missing unless the document shows it should be there.
"""
import re
from typing import List

from resume_agent.model.validation import Issue, Severity
from resume_agent.validator.rules.base import SectionContext, SectionRule

_ANY_DASH = "[-–—\u00ad\u2010\u2011\u2012\u2212]"
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_POINT = rf"(?:{_MONTH}\s*['’]?\s*\d{{2,4}}|\d{{1,2}}/(?:19|20)\d\d|(?:19|20)\d\d)"
_DATES = re.compile(rf"{_POINT}\s*(?:{_ANY_DASH}|\bto\b)\s*(?:{_POINT}|present|current)|{_MONTH}\s+(?:19|20)\d\d",
                    re.I)
_BULLET = re.compile(r"^\s*[•●▪■◦‣]")
_FURNITURE = re.compile(r"\blast updated\b|\br[ée]sum[ée]\b.*\|\s*\d+$|^references available", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w/.])(?:\+\d[\d ()-]{7,16}\d|\d{9,13})(?![\w/.])")
_SPACED = re.compile(r"^(?:\w )+\w$")
_GRADES = re.compile(r"\b[cs]?gpa\b", re.I)  # belongs to education
ENTRY_SECTIONS = ("work_experience", "education", "research")


def _issue(ctx: SectionContext, severity: Severity, code: str, location: str, message: str) -> Issue:
    return Issue(code=code, severity=severity, section=ctx.name, location=location, message=message)


def _lines_of(value) -> List[str]:
    if isinstance(value, list):
        return [t for entry in value for t in entry.lines]
    return list(getattr(value, "items", []))


class MissedDatesRule(SectionRule):
    """V1: an entry without dates, or no total experience, although dates are written."""

    ENTRY, TOTAL = "DATES_MISSED", "TOTAL_EXPERIENCE_MISSED"
    severity = Severity.ERROR

    def applies_to(self, section_name: str) -> bool:
        return section_name in ENTRY_SECTIONS + ("profile",)

    def check(self, ctx: SectionContext) -> List[Issue]:
        if ctx.name == "profile":
            jobs = [e for e in (ctx.resume.work_experience or []) if e.type != "highlights"]
            if ctx.value.total_experience is None and any(_DATES.search(t) for e in jobs for t in e.lines):
                return [_issue(ctx, self.severity, self.TOTAL, "total_experience",
                               "the work entries hold dates, but no total was computed")]
            return []
        return [_issue(ctx, self.severity, self.ENTRY, f"entry {i}", "dates are written here but were not read")
                for i, e in enumerate(ctx.value)
                if e.type != "highlights" and not e.dates and any(_DATES.search(t) for t in e.lines)]


class PageFurnitureRule(SectionRule):
    """V5: a header or footer line that ended up inside a section."""

    ENTRY, LIST = "FURNITURE_IN_ENTRY", "FURNITURE_IN_LIST"
    severity = Severity.WARNING
    MARGIN = 0.08

    def applies_to(self, section_name: str) -> bool:
        return section_name not in ("profile", "contact")

    def check(self, ctx: SectionContext) -> List[Issue]:
        repeated = self._repeated(ctx)
        found = [t for t in _lines_of(ctx.value) if _FURNITURE.search(t) or self._key(t) in repeated]
        if not found:
            return []
        entries = ctx.name in ENTRY_SECTIONS
        return [_issue(ctx, Severity.ERROR if entries else self.severity, self.ENTRY if entries else self.LIST,
                       "section", f"page header or footer text inside the section: {found[0][:60]}")]

    def _repeated(self, ctx) -> set:
        pages = {}
        for page in range(ctx.provider.page_count()):
            height = ctx.provider.page_size(page)[1]
            for line in ctx.provider.page_lines(page):
                if line.bottom >= height * (1 - self.MARGIN) or line.top <= height * self.MARGIN:
                    pages.setdefault(self._key(line.text), set()).add(page)
        return {key for key, seen in pages.items() if len(seen) > 1 and len(key) > 3}

    @staticmethod
    def _key(text: str) -> str:
        return re.sub(r"\d+", "#", " ".join(text.casefold().split()))


class MissedContactRule(SectionRule):
    """V6: an email or phone number at the top of page 1 that is not in ``contact``."""

    PHONE, EMAIL = "PHONE_MISSED", "EMAIL_MISSED"
    severity = Severity.WARNING
    TOP = 0.25

    def applies_to(self, section_name: str) -> bool:
        return section_name == "contact"

    def check(self, ctx: SectionContext) -> List[Issue]:
        height = ctx.provider.page_size(0)[1]
        top = "\n".join(l.text for l in ctx.provider.page_lines(0) if l.top <= height * self.TOP)
        digits = [re.sub(r"\D", "", p)[-9:] for p in ctx.value.phones]
        emails = {e.casefold() for e in ctx.value.emails}
        issues = [_issue(ctx, self.severity, self.PHONE, "phones", f"in the header but not captured: {p}")
                  for p in _PHONE.findall(top) if re.sub(r"\D", "", p)[-9:] not in digits]
        issues += [_issue(ctx, self.severity, self.EMAIL, "emails", f"in the header but not captured: {e}")
                   for e in _EMAIL.findall(top) if e.casefold() not in emails]
        return issues


class NameProminenceRule(SectionRule):
    """V6: the name is normally the largest text on page 1."""

    code = "NAME_NOT_PROMINENT"
    severity = Severity.WARNING

    def applies_to(self, section_name: str) -> bool:
        return section_name == "profile"

    def check(self, ctx: SectionContext) -> List[Issue]:
        lines = ctx.provider.page_lines(0)
        if not lines:
            return []
        largest = max(lines, key=lambda l: l.size)
        usual = sorted(l.size for l in lines)[len(lines) // 2]
        if largest.size < 1.5 * usual:  # nothing stands out
            return []
        name = (ctx.value.name or "").casefold()
        if not name:
            return [_issue(ctx, self.severity, self.code, "name", f"no name, but the page shows: {largest.text[:60]}")]
        big = " ".join(l.text for l in lines if l.size >= 0.95 * largest.size).casefold()
        if set(re.findall(r"[^\W\d_]{2,}", name)) & set(re.findall(r"[^\W\d_]{2,}", big)):
            return []
        return [_issue(ctx, self.severity, self.code, "name", f"the largest text is: {largest.text[:60]}")]


class ProfileShapeRule(SectionRule):
    """V7: profile details should be a few short header lines."""

    MIXED, SPACED = "PROFILE_HOLDS_SECTION_TEXT", "SPACED_HEADING_IN_PROFILE"
    severity = Severity.WARNING

    def applies_to(self, section_name: str) -> bool:
        return section_name == "profile"

    def check(self, ctx: SectionContext) -> List[Issue]:
        details = ctx.value.details
        issues = []
        long_prose = [t for t in details if len(t.split()) >= 10]
        if any(_BULLET.match(t) or _DATES.search(t) or _GRADES.search(t) for t in details) or len(long_prose) >= 4:
            issues.append(_issue(ctx, Severity.ERROR, self.MIXED, "details",
                                 "holds bullets, dates, grades or paragraphs that look like another section"))
        if any(_SPACED.match(t) for t in details):
            issues.append(_issue(ctx, self.severity, self.SPACED, "details",
                                 "letter-spaced text was not read; it may be the title"))
        return issues


class ValueShapeRule(SectionRule):
    """V7: empty sections, placeholders, duplicates and proficiency levels among skills."""

    EMPTY, PLACEHOLDER = "SECTION_EMPTY", "PLACEHOLDER_VALUE"
    DUPLICATE, MIXED = "DUPLICATE_LINK", "PROFICIENCY_AMONG_SKILLS"
    severity = Severity.WARNING
    _FAKE = re.compile(r"\.\.\.|…|^x+@x+\.|0{9,}|123-456-7890|fakeemail", re.I)

    def applies_to(self, section_name: str) -> bool:
        return section_name not in ENTRY_SECTIONS + ("profile",)

    def check(self, ctx: SectionContext) -> List[Issue]:
        if ctx.name == "contact":
            return self._contact(ctx)
        items = getattr(ctx.value, "items", None)
        if items is None:
            return []
        if not items:
            return [_issue(ctx, self.severity, self.EMPTY, "items", "the heading was found but nothing was filed")]
        if ctx.name == "skills" and any("proficiency" in t.casefold() for t in items):
            return [_issue(ctx, self.severity, self.MIXED, "items", "proficiency levels listed as skills")]
        return []

    def _contact(self, ctx) -> List[Issue]:
        c = ctx.value
        issues = [_issue(ctx, self.severity, self.PLACEHOLDER, "contact", f"looks like a placeholder: {v}")
                  for v in c.emails + c.phones + c.links if self._FAKE.search(v)]
        keys = [re.sub(r"^(https?://)?(www\.)?|/$", "", u.casefold()) for u in c.links]
        if len(keys) != len(set(keys)):
            issues.append(_issue(ctx, self.severity, self.DUPLICATE, "links", "the same address is listed twice"))
        return issues
