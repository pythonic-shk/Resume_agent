"""Recognising a section heading that ended up among a section's lines.

Kept apart from the parser; an entry point can pass the parser's vocabulary in.
"""
import re
from typing import Mapping, Optional, Sequence

_DEFAULT = {
    "work_experience": ["experience", "work experience", "professional experience", "employment",
                        "employment history", "work history", "career history"],
    "education": ["education", "academic background", "qualifications", "educational qualifications"],
    "skills": ["skills", "technical skills", "key skills", "core competencies"],
    "projects": ["projects", "personal projects", "key projects"],
    "summary": ["summary", "professional summary", "objective", "career objective"],
    "certification": ["certifications", "certification", "licenses and certifications"],
    "achievements": ["achievements", "awards", "honors and awards"],
}


class HeadingCatalog:
    # only major sections: sub-labels such as "Learning" or "Graduate" are ordinary content
    MAJOR = tuple(_DEFAULT)

    def __init__(self, sections: Optional[Mapping[str, Sequence[str]]] = None):
        source = sections or _DEFAULT
        self._aliases = {self._key(alias): name for name, aliases in source.items()
                         if name in self.MAJOR for alias in aliases}

    def section_of(self, line: str) -> Optional[str]:
        if len(line.split()) > 4 or not line.strip().rstrip(":").replace("&", "").replace(" ", "").isalpha():
            return None
        return self._aliases.get(self._key(line))

    @staticmethod
    def _key(text: str) -> str:
        return re.sub(r"[^a-z]", "", re.sub(r"\band\b", " ", text.lower()))
