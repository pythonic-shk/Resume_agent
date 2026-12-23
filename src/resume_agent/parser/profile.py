"""The profile: name, title, total experience and whatever else sits in the header."""
from typing import List, Optional, Sequence

from ..model.sections import Entry, Profile, TotalExperience
from .config import Vocabulary
from .dates import ExperienceCalculator
from .text import compact


class TitleFinder:
    """The title written under the name; otherwise the title of the latest job."""

    def __init__(self, vocab: Vocabulary, experience: ExperienceCalculator):
        self._vocab, self._experience = vocab, experience

    def find(self, header: Sequence[str], jobs: Sequence[Entry]) -> Optional[str]:
        words = self._vocab.title_words
        for text in header[:10]:
            if words.search(text) and ":" not in text and len(text.split()) <= 8:
                return text
        job = self._experience.latest_job(jobs)
        if job:
            parts = [job.title] if job.title is not None else [
                p for line in job.lines[:3] for p in line.split(" | ")]
            for part in parts:
                if words.search(part) and len(part.split()) <= 10:
                    return part
        return None


class ProfileBuilder:
    def __init__(self, vocab: Vocabulary, titles: TitleFinder):
        self._vocab, self._titles = vocab, titles

    def build(self, name: Optional[str], header: List[str], jobs: Sequence[Entry],
              total: Optional[TotalExperience]) -> Profile:
        v = self._vocab
        title = self._titles.find(header, jobs)
        details = [t for t in header  # whatever else sits in the header
                   if t != title and len(t) > 3 and not (v.email.search(t) or v.url.search(t) or v.phone.search(t))
                   and not (name and compact(name) in compact(t))]
        return Profile(name=name, title=title, total_experience=total, details=details)
