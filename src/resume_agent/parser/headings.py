"""Deciding whether a line is a section heading, and which section it opens."""
import difflib
import re
from abc import ABC, abstractmethod
from typing import Optional, Sequence, Tuple

from .config import Vocabulary
from .text import compact


class HeadingRule(ABC):
    """One way of recognising a heading that is not in the word list. Add a rule, change nothing else."""

    @abstractmethod
    def match(self, text: str) -> Optional[str]:
        """The section name, or None."""


class KeywordHeadingRule(HeadingRule):
    """"Project Experience" is projects, "Academic Achievements" is achievements."""

    def __init__(self, rules):
        self._rules = rules

    def match(self, text):
        for pattern, section in self._rules:
            if pattern.search(text):
                return section
        return None


class FuzzyHeadingRule(HeadingRule):
    """Typos: "Eduction", "Experiance"."""

    def __init__(self, aliases, cutoff: float = 0.85, min_length: int = 6):
        self._aliases, self._cutoff, self._min_length = aliases, cutoff, min_length

    def match(self, text):
        key = compact(text)
        if len(key) >= self._min_length:
            close = difflib.get_close_matches(key, self._aliases, n=1, cutoff=self._cutoff)
            if close:
                return self._aliases[close[0]]
        return None


class HeadingMatcher:
    def __init__(self, vocab: Vocabulary, loose_rules: Optional[Sequence[HeadingRule]] = None):
        self._vocab = vocab
        self._loose_rules = list(loose_rules) if loose_rules is not None else [
            KeywordHeadingRule(vocab.keyword_rules), FuzzyHeadingRule(vocab.aliases)]

    def heading_of(self, text: str, size: float = 0, bold: bool = False, body: float = 10
                   ) -> Optional[Tuple[str, str]]:
        """Return (section, inline_content) or None."""
        aliases = self._vocab.aliases
        head, colon, rest = text.partition(":")
        key = compact(head)
        if key not in aliases and head.isupper() and "|" in head:
            key = compact(head.split("|")[0])  # heading sharing its row with a note
        if key not in aliases:
            work = re.search(r"(experience|employment|work history|career history)\s*:?$",
                             text.strip(), re.I)
            short = len(text.split()) <= 4 and text[:1].isalpha()
            if work and short and (text.isupper() or (bold and text.istitle())):
                return "work_experience", ""
            words = text.split()
            prominent = size > body * 1.15 or text.isupper() or bold
            if prominent and text[:1].isalpha() and len(words) <= 8 and not {"|", ":"} & set(text):
                for part in re.split(r"/|&|,|\band\b", text, flags=re.I):
                    if compact(part) in aliases:
                        return aliases[compact(part)], ""
            return None
        styled = bold or size > body * 1.08 or head.isupper()
        if styled or not rest.strip():
            return aliases[key], rest.strip()
        return None

    @staticmethod
    def could_be_heading(text: str, max_words: int = 5) -> bool:
        return (text[:1].isalpha() and len(text.split()) <= max_words
                and not text.endswith((".", ",")) and not {"|", ":"} & set(text)
                and not any(c.isdigit() for c in text))

    def loose_heading(self, text: str) -> Optional[str]:
        """Keyword, then fuzzy match. Returns a section name or None."""
        if (not self.could_be_heading(text) or self._vocab.title_words.search(text)
                or self._vocab.degree.search(text)):
            return None
        for rule in self._loose_rules:
            section = rule.match(text)
            if section:
                return section
        return None
