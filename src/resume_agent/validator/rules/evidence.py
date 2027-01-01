"""Rules that compare the output with evidence in the PDF: what is missing, misplaced or odd.

The code of each issue decides its score cap (``ValidatorSettings.issue_caps``). An error means
data was lost or misplaced (``needs_review``); a warning means one value is doubtful.
Nothing is flagged as missing unless the document shows it should be there.
"""
import re
from typing import List

from resume_agent.model.validation import Issue, Severity
from resume_agent.places import PlaceMatcher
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
_LEVEL_ONLY = re.compile(r"^\W*(?:(?:native|professional|limited|full|elementary|working|bilingual|basic|intermediate|"
                         r"advanced|fluent|mother tongue)[\s-]*)+(?:proficiency|speaker|level)?\W*$", re.I)
_KNOWN_SKILLS = frozenset((
    "python java javascript typescript c c++ c# php ruby go kotlin swift sql html css scss react angular vue "
    "node node.js django flask spring express bootstrap tailwind firebase mongodb mysql postgresql redis "
    "docker kubernetes aws azure gcp heroku git linux ionic flutter android ios capacitor serverless lambda "
    "rest api tensorflow pytorch pandas numpy js").split())
_YEAR_LED = re.compile(r"^(?:19|20)\d\d(?:\s*[-–—\u00ad\u2010]\s*\d{2,4})?\s*(?:\||\s)")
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


class SplitDateRule(SectionRule):
    """A date range written over two lines ("May 2019 -" / "July 2019") that was never joined."""

    code = "DATE_RANGE_SPLIT"
    severity = Severity.ERROR
    _OPEN = re.compile(rf"^(?:{_MONTH}\s*(?:19|20)\d\d|\d{{1,2}}/(?:19|20)\d\d)\s*{_ANY_DASH}(?:\s*\||\s*$)", re.I)

    def applies_to(self, section_name: str) -> bool:
        return section_name != "contact"

    def check(self, ctx: SectionContext) -> List[Issue]:
        lines = ctx.value.details if ctx.name == "profile" else _lines_of(ctx.value)
        found = [t for t in lines if self._OPEN.match(t)]
        if not found:
            return []
        return [_issue(ctx, self.severity, self.code, "section", f"a date range is cut in two: {found[0][:50]}")]


class MergedEntryRule(SectionRule):
    """Two education lines that each start with their own year are two entries."""

    code = "ENTRIES_MERGED"
    severity = Severity.WARNING

    def applies_to(self, section_name: str) -> bool:
        return section_name == "education"

    def check(self, ctx: SectionContext) -> List[Issue]:
        return [_issue(ctx, self.severity, self.code, f"entry {i}", "holds more than one dated entry")
                for i, e in enumerate(ctx.value) if sum(bool(_YEAR_LED.match(t)) for t in e.lines) > 1]


class CutSectionRule(SectionRule):
    """Finds the lines under a section's heading on the page and asks whether they are in the section.

    Grounding cannot see this: it only checks what was captured, not what was left out.
    """

    code = "SECTION_CUT_SHORT"
    severity = Severity.ERROR
    MIN_CAPTURE = 0.7
    HEADINGS = {"projects": ("projects", "academic projects", "personal projects"),
                "education": ("education",), "achievements": ("achievements",),
                "work_experience": ("experience", "work experience", "professional experience")}

    def applies_to(self, section_name: str) -> bool:
        return section_name in self.HEADINGS

    def check(self, ctx: SectionContext) -> List[Issue]:
        region = self._region(ctx, self.HEADINGS[ctx.name])
        if len(region) < 3:
            return []
        entries = ctx.value if isinstance(ctx.value, list) else None
        texts = _lines_of(ctx.value) + [str(e.dates) for e in entries or [] if e.dates]
        have = set(self._words(" ".join(texts)))
        lost = [t for t in region if len(set(self._words(t)) & have) < 0.6 * len(set(self._words(t)))]
        if 1 - len(lost) / len(region) >= self.MIN_CAPTURE:
            return []
        return [_issue(ctx, self.severity, self.code, "section",
                       f"{len(lost)} of {len(region)} lines under the heading are not in it, e.g. {lost[0][:50]}")]

    def _region(self, ctx, names) -> List[str]:
        """Lines below the heading, in its column, up to the next heading-like line."""
        known = {n for group in self.HEADINGS.values() for n in group} | {
            "skills", "technical skills", "languages", "interests", "certificates", "certifications",
            "publications", "summary", "research", "coursework", "awards", "links", "activities"}
        for page in range(ctx.provider.page_count()):
            lines = ctx.provider.page_lines(page)
            head = next((l for l in lines if l.text.casefold().strip(" :") in names), None)
            if not head:
                continue
            same_row = [l.x0 for l in lines if abs(l.top - head.top) < 8 and l.x0 > head.x0 + 40]
            right = min(same_row, default=ctx.provider.page_size(page)[0])
            low = ctx.provider.page_size(page)[1] * 0.92  # below it: page footer
            column = sorted((l for l in lines if head.top + 2 < l.top < low and head.x0 - 8 <= l.x0 < right - 8),
                            key=lambda l: l.top)
            region = []
            for l in column:
                if l.text.casefold().strip(" :") in known or (l.size >= head.size * 0.95 and head.size > 11):
                    break
                if len(self._words(l.text)) >= 3:
                    region.append(l.text)
            return region
        return []

    @staticmethod
    def _words(text: str) -> List[str]:
        return re.findall(r"[^\W_]{2,}", text.casefold())


class MisplacedContactRule(SectionRule):
    """A location, a web address or schooling left in the profile."""

    ADDRESS, LINK, EDUCATION = "ADDRESS_IN_PROFILE", "LINK_IN_PROFILE", "EDUCATION_IN_PROFILE"
    severity = Severity.WARNING
    _LINK = re.compile(r"https?://|\bwww\.|\b(?:linkedin|github)\b|\b[\w-]+\.(?:com|io|dev|app|net|org|me)\b", re.I)
    _SCHOOL = re.compile(r"\b(?:b\.?tech|m\.?tech|b\.e\.|bachelor|master of|institute of|university|college|"
                         r"semester|cgpa)", re.I)

    def __init__(self):
        self._places = PlaceMatcher()

    def applies_to(self, section_name: str) -> bool:
        return section_name == "profile"

    def check(self, ctx: SectionContext) -> List[Issue]:
        details = ctx.value.details
        def is_address(text):  # a lone city under "Indian Institute of" ends a school's name
            i = details.index(text)
            school = "," not in text and any(re.search(r"\b(?:university|institute|college|school)\b", t, re.I)
                                             for t in details[max(0, i - 3):i])
            return self._places.is_place(text) and not school

        checks = ((self.ADDRESS, is_address, "a location belongs in contact.address"),
                  (self.LINK, self._LINK.search, "a web address belongs under contact or links"),
                  (self.EDUCATION, self._SCHOOL.search, "schooling belongs under education"))
        return [_issue(ctx, self.severity, code, "details", f"{why}: {found[0][:50]}")
                for code, match, why in checks for found in [[t for t in details if match(t)]] if found]


class LinkTextRule(SectionRule):
    """A link given as its printed label rather than the address it opens."""

    code = "LINK_TEXT_NOT_ADDRESS"
    severity = Severity.WARNING
    _ADDRESS = re.compile(r"^(?:https?://|www\.)\S+$|^[\w-]+(?:\.[\w-]+)+(?:/\S*)?$", re.I)

    def applies_to(self, section_name: str) -> bool:
        return section_name in ("contact", "links")

    def check(self, ctx: SectionContext) -> List[Issue]:
        values = ctx.value.links if ctx.name == "contact" else ctx.value.items
        targets = [u for u in self._targets(ctx) if not u.casefold().startswith(("mailto:", "tel:"))]
        bad = [v for v in values if not self._ADDRESS.match(v) or self._is_label(v, targets)]
        if not bad:
            return []
        return [_issue(ctx, self.severity, self.code, "links", f"printed text, not the link itself: {bad[0][:50]}")]

    @staticmethod
    def _is_label(value: str, targets: List[str]) -> bool:
        def bare(url):
            return re.sub(r"^(https?://)?(www\.)?|/$", "", url.casefold())
        if value in targets or not targets:
            return False
        same = any(bare(t) == bare(value) for t in targets)
        longer = any(bare(t).startswith(bare(value) + "/") for t in targets)
        return (same and "://" not in value) or (longer and not same)

    @staticmethod
    def _targets(ctx) -> List[str]:
        return [uri for page in range(ctx.provider.page_count()) for uri in ctx.provider.link_targets(page)]


class AmbiguousSectionRule(SectionRule):
    """"Research" may mean posts held or topics of interest; say so when the content disagrees."""

    code = "SECTION_AMBIGUOUS"
    severity = Severity.WARNING

    def applies_to(self, section_name: str) -> bool:
        return section_name in ("research", "interests")

    def check(self, ctx: SectionContext) -> List[Issue]:
        if ctx.name == "research":
            lines = _lines_of(ctx.value)
            doubtful = lines and not any(e.dates for e in ctx.value) and all(len(t.split()) <= 6 for t in lines)
            why = "only short undated topics: these may be research interests"
        else:
            doubtful = any(_DATES.search(t) for t in ctx.value.items)
            why = "dated items under interests: these may be research or work"
        return [_issue(ctx, self.severity, self.code, "section", why)] if doubtful else []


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
    SKILLS = "SKILLS_IN_PROFILE"
    severity = Severity.WARNING

    @staticmethod
    def _is_skill(text: str) -> bool:
        """A short detail made of technology names, such as "Node Js" or "Bootstrap, SCSS"."""
        words = [w for w in re.split(r"[\s,/|]+", text.casefold()) if w]
        return 0 < len(words) <= 4 and any(w.strip("().") in _KNOWN_SKILLS for w in words)

    def applies_to(self, section_name: str) -> bool:
        return section_name == "profile"

    def check(self, ctx: SectionContext) -> List[Issue]:
        details = ctx.value.details
        issues = []
        long_prose = [t for t in details if len(t.split()) >= 10]
        if any(_BULLET.match(t) or _DATES.search(t) or _GRADES.search(t) for t in details) or len(long_prose) >= 4:
            issues.append(_issue(ctx, Severity.ERROR, self.MIXED, "details",
                                 "holds bullets, dates, grades or paragraphs that look like another section"))
        if sum(self._is_skill(t) for t in details) >= 3:
            issues.append(_issue(ctx, Severity.ERROR, self.SKILLS, "details", "holds skills that belong under skills"))
        if any(_SPACED.match(t) for t in details):
            issues.append(_issue(ctx, self.severity, self.SPACED, "details",
                                 "letter-spaced text was not read; it may be the title"))
        return issues


class ValueShapeRule(SectionRule):
    """V7: empty sections, placeholders, duplicates and proficiency levels among skills."""

    EMPTY, PLACEHOLDER = "SECTION_EMPTY", "PLACEHOLDER_VALUE"
    DUPLICATE, MIXED = "DUPLICATE_LINK", "PROFICIENCY_AMONG_SKILLS"
    LABEL = "LABEL_AS_ITEM"
    LEVEL = "PROFICIENCY_IN_LANGUAGES"
    _LABELS = ("programming", "front-end development", "back-end development", "frameworks", "database",
               "databases", "software", "libraries", "tools", "languages")
    severity = Severity.WARNING
    _FAKE = re.compile(r"\.\.\.|…|^x+@x+\.|0{9,}|123-456-7890|fakeemail|example\.(?:com|org|net)|your[\w.-]*e?mail|yourname|^name[.@]|@name\.|[@/.]test\.com\b|@localhost|\.invalid\b|john\.?doe|no-?reply|asdf|(\d)\1{7,}|1234567890|555[-. ]?01\d\d", re.I)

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
        issues = []
        if ctx.name == "languages" and any(_LEVEL_ONLY.match(t) for t in items):
            issues.append(_issue(ctx, self.severity, self.LEVEL, "items", "a proficiency level is listed as a language"))
        if ctx.name == "skills" and any("proficiency" in t.casefold() for t in items):
            issues.append(_issue(ctx, self.severity, self.MIXED, "items", "proficiency levels listed as skills"))
        if ctx.name == "skills" and any(t.casefold().strip(" :") in self._LABELS for t in items):
            issues.append(_issue(ctx, self.severity, self.LABEL, "items", "a sub-label is listed as a skill"))
        return issues

    def _contact(self, ctx) -> List[Issue]:
        c = ctx.value
        issues = [_issue(ctx, self.severity, self.PLACEHOLDER, "contact", f"looks like a placeholder: {v}")
                  for v in c.emails + c.phones + c.links if self._FAKE.search(v)]
        keys = [re.sub(r"^(https?://)?(www\.)?|/$", "", u.casefold()) for u in c.links]
        if len(keys) != len(set(keys)):
            issues.append(_issue(ctx, self.severity, self.DUPLICATE, "links", "the same address is listed twice"))
        return issues
