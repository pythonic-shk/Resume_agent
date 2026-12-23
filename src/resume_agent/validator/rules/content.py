"""Rules about what the values look like, and whether something landed in the wrong place."""
import re
from typing import List

from ...model.validation import Issue, Severity
from .base import SectionContext, SectionRule

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")
_LINK = re.compile(r"(?:https?://)?[\w-]+(?:\.[\w-]+)+(?:[/?#]\S*)?", re.I)


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


class _Warning(SectionRule):
    severity = Severity.WARNING

    def _issue(self, ctx, code, location, message) -> Issue:
        return Issue(code=code, severity=self.severity, section=ctx.name, location=location, message=message)


class ContactFormatRule(_Warning):
    EMAIL, PHONE, LINK = "EMAIL_FORMAT", "PHONE_FORMAT", "LINK_FORMAT"

    def applies_to(self, section_name: str) -> bool:
        return section_name == "contact"

    def check(self, ctx: SectionContext) -> List[Issue]:
        c = ctx.value
        issues = [self._issue(ctx, self.EMAIL, f"email {i}", f"not an email address: {v}")
                  for i, v in enumerate(c.emails) if not _EMAIL.fullmatch(v.strip())]
        issues += [self._issue(ctx, self.PHONE, f"phone {i}", f"not a phone number (7 to 15 digits): {v}")
                   for i, v in enumerate(c.phones) if not 7 <= len(_digits(v)) <= 15]
        issues += [self._issue(ctx, self.LINK, f"link {i}", f"not a web address: {v}")
                   for i, v in enumerate(c.links) if not _LINK.fullmatch(v.strip())]
        return issues


class TitleRule(_Warning):
    """A job title is words: not the name, an address or a number."""

    code = "TITLE_SUSPECT"

    def applies_to(self, section_name: str) -> bool:
        return section_name == "profile"

    def check(self, ctx: SectionContext) -> List[Issue]:
        title, name = (ctx.value.title or "").strip(), (ctx.value.name or "").strip()
        if not title:
            return []
        if ("@" in title or "http" in title.lower() or "www." in title.lower() or len(_digits(title)) >= 5
                or title.casefold() == name.casefold() or len(title.split()) > 15):
            return [self._issue(ctx, self.code, "title", f"does not look like a job title: {title}")]
        return []


class LeakageRule(_Warning):
    """Text that belongs elsewhere: contact details among skills, or one job's line in another job."""

    CONTACT, REPEATED = "LEAKED_CONTACT", "REPEATED_LINE"
    LISTS = ("skills", "languages", "interests")
    MIN_WORDS = 8  # short lines ("Responsibilities:") repeat legitimately

    def applies_to(self, section_name: str) -> bool:
        return section_name in self.LISTS + ("work_experience",)

    def check(self, ctx: SectionContext) -> List[Issue]:
        return self._contacts(ctx) if ctx.name in self.LISTS else self._repeats(ctx)

    def _contacts(self, ctx) -> List[Issue]:
        phones = [_digits(p) for p in ctx.resume.contact.phones if len(_digits(p)) >= 7]
        issues = []
        for i, item in enumerate(ctx.value.items):
            if _EMAIL.search(item) or any(p in _digits(item) for p in phones):
                issues.append(self._issue(ctx, self.CONTACT, f"item {i}", "contains an email or phone number"))
        return issues

    def _repeats(self, ctx) -> List[Issue]:
        seen, issues = {}, []
        for i, entry in enumerate(ctx.value):
            for line in entry.lines:
                key = " ".join(line.casefold().split())
                if len(key.split()) >= self.MIN_WORDS and seen.setdefault(key, i) != i:
                    issues.append(self._issue(ctx, self.REPEATED, f"entry {i}",
                                              f"a line is also in entry {seen[key]}: {line[:60]}"))
        return issues
