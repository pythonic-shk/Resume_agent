"""Contact values the plain patterns miss."""
import re
from typing import List, Optional, Sequence

from resume_agent.places import PlaceMatcher

_NINE = re.compile(r"(?<![\w/+.-])\d{9}(?![\w/.-])")

class ShortPhoneFinder:
    """A bare 9-digit number is a phone only when it shares its line with an email address."""

    def __init__(self, email: re.Pattern):
        self._email = email

    def find(self, lines: Sequence[str]) -> List[str]:
        return [n for t in lines if self._email.search(t) for n in _NINE.findall(self._email.sub(" ", t))]


class SplitAddressRepairer:
    """Some icon fonts draw the "www" of a web address with no width, so word extraction loses it
    and only ".example.com" remains. The text spans still hold it."""

    def find(self, page) -> List[str]:
        found = []
        for block in page.get_text("dict")["blocks"]:
            spans = [s for line in block.get("lines", []) for s in line["spans"]]  # often one line each
            for first, second in zip(spans, spans[1:]):
                rest = re.match(r"\.[\w-]+(?:\.[\w-]+)+(?:/\S*)?", second["text"])
                if rest and first["text"].rstrip().endswith("www"):
                    found.append("www" + rest.group(0))
        return found


class HeaderAddressFinder:
    """A location written under the name, with no "Contact" heading above it."""

    def __init__(self, places: Optional[PlaceMatcher] = None):
        self._places = places or PlaceMatcher()

    def find(self, header: Sequence[str]) -> Optional[str]:
        return next((text for text in header[:10] if "|" not in text and self._places.is_place(text)), None)
