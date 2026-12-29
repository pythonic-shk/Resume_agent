"""Clean-up steps applied to the sorted sections, one small class each (add a step, change nothing else)."""
import json
import re
from pathlib import Path
from abc import ABC, abstractmethod
from typing import List, Optional

from resume_agent.parser.config import Vocabulary
from resume_agent.parser.dates import DateParser
from resume_agent.parser.section_content import SectionContent


class SectionStep(ABC):
    @abstractmethod
    def apply(self, content: SectionContent) -> None: ...


class UnknownHeadingResolver:
    """Refile "other:" sections whose content is clear; report every one."""

    def __init__(self, vocab: Vocabulary, dates: DateParser):
        self._vocab, self._dates = vocab, dates

    def classify_content(self, lines: list) -> Optional[str]:
        """Guess an unknown section from what is in it. None when unsure."""
        v = self._vocab
        text = " ".join(lines)
        if any(self._dates.job_date(t) for t in lines):
            if v.degree.search(text):
                return "education"
            if v.title_words.search(text):
                return "work_experience"
            return None
        items = [i for t in lines for i in re.split(r"[,|;•]", t.split(":", 1)[-1]) if i.strip()]
        if (len(items) >= 3 and all(len(i.split()) <= 4 for i in items)
                and sum(bool(v.skill_hints.search(i)) for i in items) >= 0.3 * len(items)):
            return "skills"
        return None

    def classify_heading(self, heading: str) -> Optional[str]:
        """"University Projects" holds dates and a university, but its own name says what it is."""
        named = any(section == "projects" and rule.search(heading) for rule, section in self._vocab.keyword_rules)
        return "projects" if named else None

    def resolve(self, content: SectionContent) -> List[dict]:
        unknown = []
        for key in [k for k in content.names() if k.startswith("other: ")]:
            guess = self.classify_heading(key[7:]) or self.classify_content(content.lines[key])
            unknown.append({"heading": key[7:], "filed_under": guess or key})
            if guess:
                if guess == "work_experience" and content.get(guess):
                    content.lines[guess].append(self._vocab.NEW_BLOCK)
                content.merge_into(guess, key)
        return unknown


class ResearchRelabeler(SectionStep):
    """Dated entries under an "interests" heading are research positions, not interests."""

    def __init__(self, dates: DateParser):
        self._dates = dates

    def apply(self, content):
        if any(self._dates.date_range(t) for t in content.get("interests")):
            content.rename("interests", "research")


class SummaryContactMover(SectionStep):
    """A short "summary" made mostly of contact details is the contact block."""

    def __init__(self, vocab: Vocabulary):
        self._vocab = vocab

    def apply(self, content):
        v, summary = self._vocab, content.get("summary")
        details = [t for t in summary if v.email.search(t) or v.url.search(t) or v.phone.search(t)]
        if details and len(details) >= 0.3 * len(summary) and all(len(t.split()) <= 8 for t in summary):
            content.merge_into("contact", "summary")


class EntryNoiseFilter(SectionStep):
    """Page footers that only hold web addresses, and a table's header row, are not content."""

    def __init__(self, vocab: Vocabulary):
        self._vocab = vocab

    def apply(self, content):
        v = self._vocab
        for name in ("education", "work_experience", "projects", "certification"):
            if content.has(name):
                content.lines[name] = [
                    t for t in content.lines[name]
                    if t == v.NEW_BLOCK or v.separator.sub("", v.url.sub("", v.email.sub("", t))).strip()]
        if content.has("education"):
            content.lines["education"] = [t for t in content.lines["education"] if not (
                "|" in t and not re.search(r"\d", t)
                and re.match(r"(year|degree|course|qualification|exam)", t, re.I))]


class HeadingLog:
    """Unrecognised headings, one JSON record per line, collected across resumes."""

    def __init__(self, path: str):
        self._path = path

    def write(self, source: str, unknown: List[dict]) -> None:
        """Always creates the file (empty if nothing was unrecognised), then adds one line per heading."""
        path = Path(self._path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            for u in unknown:
                f.write(json.dumps({"file": str(source), **u}, ensure_ascii=False) + "\n")