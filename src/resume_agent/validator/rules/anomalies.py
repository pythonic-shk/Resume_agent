"""Content that does not fit the section it is in, and dates or entries that cannot be right."""
import re
import statistics
from typing import List

from resume_agent.model.validation import Issue, Severity
from resume_agent.places import PlaceMatcher
from resume_agent.validator.dates import PeriodReader
from resume_agent.validator.rules.base import SectionContext, SectionRule
from resume_agent.validator.rules.evidence import _DATES, _EMAIL, _KNOWN_SKILLS, _PHONE

_ENTRIES = ("work_experience", "education", "research")
_KEYWORD_LISTS = ("skills", "languages", "interests", "coursework")


def _texts(value) -> List[str]:
    if isinstance(value, list):
        return [t for entry in value for t in entry.lines]
    return list(getattr(value, "items", []))


class _Rule(SectionRule):
    severity = Severity.WARNING

    def _issue(self, ctx, code, location, message) -> Issue:
        return Issue(code=code, severity=self.severity, section=ctx.name, location=location, message=message)


class StrayContentRule(_Rule):
    """Contact details or dates where they do not belong, sentences among skills, skills elsewhere."""

    CONTACT, DATE = "STRAY_CONTACT", "STRAY_DATE"
    SENTENCE, KEYWORDS = "SENTENCE_IN_SKILLS", "SKILL_LIST_ELSEWHERE"
    MAX_SKILL_WORDS = 12

    def applies_to(self, section_name: str) -> bool:
        return section_name not in ("contact", "profile", "unnamed", "reference")

    def check(self, ctx: SectionContext) -> List[Issue]:
        texts, found = _texts(ctx.value), []
        if ctx.name not in _KEYWORD_LISTS:  # those are already covered by LEAKED_CONTACT
            found += [(self.CONTACT, t) for t in texts if _EMAIL.search(t) or re.search(r"\+\d[\d ()-]{8,}\d", t)]
        else:
            found += [(self.DATE, t) for t in texts if _DATES.search(t)]
        if ctx.name == "skills":
            found += [(self.SENTENCE, t) for t in texts if len(t.split()) >= self.MAX_SKILL_WORDS]
        if ctx.name in ("achievements", "projects", "summary", "education", "responsibilities"):
            found += [(self.KEYWORDS, t) for t in texts if self._is_skill_list(t)]
        why = {self.CONTACT: "contact details", self.DATE: "a date", self.SENTENCE: "a sentence, not a skill",
               self.KEYWORDS: "a list of skills"}
        first = {}
        for code, text in found:
            first.setdefault(code, text)
        return [self._issue(ctx, code, "section", f"holds {why[code]}: {text[:50]}") for code, text in first.items()]

    @staticmethod
    def _is_skill_list(text: str) -> bool:
        if re.search(r"tech|tool|skill|stack|course|language", text[:30], re.I):  # labelled on purpose
            return False
        parts = [p.strip(" .").casefold() for p in text.split(",")]
        return (len(parts) >= 5 and all(0 < len(p.split()) <= 3 for p in parts)
                and sum(p in _KNOWN_SKILLS for p in parts) >= 3)


class EntryDatesRule(_Rule):
    """Dates that cannot be read, or a job with no start. (Start after end is DATE_ORDER.)"""

    UNPARSEABLE, NO_START = "DATE_UNPARSEABLE", "START_DATE_MISSING"

    def __init__(self):
        self._reader = PeriodReader()

    def applies_to(self, section_name: str) -> bool:
        return section_name in _ENTRIES

    def check(self, ctx: SectionContext) -> List[Issue]:
        issues = []
        for i, entry in enumerate(ctx.value):
            if entry.type == "highlights":
                continue
            if entry.dates and self._reader.read(entry.dates) is None:
                issues.append(self._issue(ctx, self.UNPARSEABLE, f"entry {i}", f"cannot read: {entry.dates}"))
            elif ctx.name == "work_experience" and not self._has_start(entry.dates):
                issues.append(self._issue(ctx, self.NO_START, f"entry {i}", "no start date"))
        return issues

    @staticmethod
    def _has_start(dates) -> bool:
        # a single month is a complete period; "- 2020" or "till 2020" has lost its start
        return bool(dates) and not re.match(r"\s*(?:[-–—\u00ad\u2010]|(?:to|till|until)\b)", dates, re.I)


class EntryShapeRule(_Rule):
    """Empty or repeated entries and items: a sign the parser split or copied something."""

    EMPTY, DUPLICATE = "ENTRY_EMPTY", "DUPLICATE_CONTENT"

    def applies_to(self, section_name: str) -> bool:
        return section_name not in ("contact", "profile")

    def check(self, ctx: SectionContext) -> List[Issue]:
        if isinstance(ctx.value, list):
            issues = [self._issue(ctx, self.EMPTY, f"entry {i}", "an entry with no text")
                      for i, e in enumerate(ctx.value) if not any(t.strip() for t in e.lines)]
            if not ctx.value:
                issues.append(self._issue(ctx, self.EMPTY, "section", "the section has no entries"))
            keys = [" ".join(e.lines).casefold() for e in ctx.value if e.lines]
        else:
            issues, keys = [], [t.casefold() for t in getattr(ctx.value, "items", []) if len(t.split()) >= 5]
        if len(keys) != len(set(keys)):
            issues.append(self._issue(ctx, self.DUPLICATE, "section", "the same content appears twice"))
        return issues


class FontShiftRule(_Rule):
    """A line set much larger than its section is often a heading that was swallowed."""

    code = "FONT_SHIFT"
    RATIO = 1.35

    def applies_to(self, section_name: str) -> bool:
        return section_name not in ("contact", "profile", "unnamed")

    def check(self, ctx: SectionContext) -> List[Issue]:
        holders = ctx.value if isinstance(ctx.value, list) else [ctx.value]
        inside = []
        for ref in (r for h in holders for r in h.source_reference if 0 <= r.page_id < ctx.provider.page_count()):
            x0, y0, x1, y1 = ref.bbox
            inside += [l for l in ctx.provider.page_lines(ref.page_id)
                       if y0 - 1 <= (l.top + l.bottom) / 2 <= y1 + 1 and x0 - 2 <= l.x0 <= x1]
        if len(inside) < 5:
            return []
        usual = statistics.median(l.size for l in inside)
        content = " ".join(_texts(ctx.value)).casefold()  # a heading left out of the content is normal
        odd = [l for l in inside[1:] if l.size > self.RATIO * usual and len(re.findall(r"[^\W\d_]", l.text)) >= 4
               and l.text.casefold() in content]
        return [self._issue(ctx, self.code, "section", f"much larger than its section: {odd[0].text[:50]}")] if odd else []


class PossibleAddressRule(_Rule):
    """Shaped like "Place, Place" but not confirmed by the place data."""

    code = "POSSIBLE_ADDRESS"

    def __init__(self):
        self._places = PlaceMatcher()

    def applies_to(self, section_name: str) -> bool:
        return section_name == "profile"

    def check(self, ctx: SectionContext) -> List[Issue]:
        odd = [t for t in ctx.value.details
               if self._places.looks_like_address(t) and not self._places.is_place(t)
               and not any(w.strip(" .").casefold() in _KNOWN_SKILLS for w in t.split(","))]
        return [self._issue(ctx, self.code, "details", f"may be an address: {odd[0][:50]}")] if odd else []


class PhoneLengthRule(_Rule):
    """A country code fixes how many digits follow it."""

    code = "PHONE_DIGIT_COUNT"
    NATIONAL = {"91": 10, "1": 10}

    def applies_to(self, section_name: str) -> bool:
        return section_name == "contact"

    def check(self, ctx: SectionContext) -> List[Issue]:
        issues = []
        for phone in ctx.value.phones:
            match = re.match(r"^\s*\(?\+(91|1)(?!\d)\)?(.*)$", phone)
            if match and len(re.sub(r"\D", "", match[2])) != self.NATIONAL[match[1]]:
                issues.append(self._issue(ctx, self.code, "phones", f"wrong number of digits: {phone}"))
        return issues


class UnsectionedRule(_Rule):
    """The parser kept text it could not place; someone should look at it."""

    code = "UNSECTIONED_TEXT"

    def applies_to(self, section_name: str) -> bool:
        return section_name == "unnamed"

    def check(self, ctx: SectionContext) -> List[Issue]:
        items = ctx.value.items
        return [self._issue(ctx, self.code, "items",
                            f"{len(items)} line(s) belong to no section: {items[0][:50]}")] if items else []
