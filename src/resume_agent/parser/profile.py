"""The profile: name, title, total experience and whatever else sits in the header."""
from typing import List, Optional, Sequence

from resume_agent.model.sections import Entry, Profile, TotalExperience
from resume_agent.parser.config import Vocabulary
from resume_agent.parser.dates import ExperienceCalculator
from resume_agent.parser.text import compact


class TitleFinder:
    """The title written under the name; otherwise the title of the latest job."""

    def __init__(self, vocab: Vocabulary, experience: ExperienceCalculator):
        self._vocab, self._experience = vocab, experience

    def _is_title(self, text: str) -> bool:
        return bool(self._vocab.title_words.search(text)) and ":" not in text and len(text.split()) <= 8

    def _with_neighbour(self, title: str, following: Sequence[str]) -> str:
        """Two short roles written one after the other are both titles."""
        for other in following:
            if self._is_title(other) and all(len(t.split()) <= 4 and not set(t) & set(".,0123456789")
                                             for t in (title, other)):
                return f"{title} | {other}"
        return title

    def find(self, header: Sequence[str], jobs: Sequence[Entry]) -> Optional[str]:
        words = self._vocab.title_words
        for i, text in enumerate(header[:10]):
            if self._is_title(text):
                return self._with_neighbour(text, header[i + 1:i + 2])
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
        used = title.split(" | ") if title else []
        details = [t for t in header  # whatever else sits in the header
                   if t not in used and t != title and len(t) > 3 and not (v.email.search(t) or v.url.search(t) or v.phone.search(t))
                   and not (name and compact(name) in compact(t))]
        return Profile(name=name, title=title, total_experience=total, details=details)
