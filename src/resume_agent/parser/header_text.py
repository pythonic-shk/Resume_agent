"""Tidying the header lines before the title and the details are read from them."""
import re
from typing import List, Sequence

from resume_agent.parser.text import Text, refs_of_text

_ADDRESS_OR_SITE = re.compile(r"^(?:(?:https?://|www\.)\S+|(?:linkedin|github|portfolio|website)\s*:?)$", re.I)
_SPACED = re.compile(r"^(?:[^\W\d_] ){2,}[^\W\d_]$")


class LetterSpacingJoiner:
    """"W E B" followed by "D E V E L O P E R" is "WEB DEVELOPER"."""

    def apply(self, header: Sequence[str]) -> List[str]:
        out, open_run = [], False
        for line in header:
            if not _SPACED.match(line):
                out.append(line)
                open_run = False
                continue
            word, refs = line.replace(" ", ""), refs_of_text(line)
            if open_run:
                word, refs = f"{out[-1]} {word}", refs_of_text(out[-1]) + refs
                out.pop()
            out.append(Text(word, refs))
            open_run = True
        return out


class LinkFragmentFilter:
    """Drops details that are only a piece of a captured link, such as ".example.com" or a handle."""

    def apply(self, details: Sequence[str], links: Sequence[str]) -> List[str]:
        return [t for t in details
                if not _ADDRESS_OR_SITE.match(t.strip())
                and (len(t.split()) > 1 or not any(t.lstrip(".@").casefold() in u.casefold() for u in links))]
