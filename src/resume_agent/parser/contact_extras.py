"""Contact values the plain patterns miss."""
import re
from typing import List, Optional, Sequence

_NINE = re.compile(r"(?<![\w/+.-])\d{9}(?![\w/.-])")

# a last part that marks a header line such as "Mapo-gu, Seoul, Republic of Korea" as an address
_COUNTRIES = ("india", "republic of korea", "south korea", "korea", "united states", "usa", "u.s.a",
              "united kingdom", "uk", "canada", "australia", "germany", "france", "singapore", "china",
              "japan", "netherlands", "ireland", "pakistan", "bangladesh", "nepal", "sri lanka", "uae",
              "united arab emirates", "brazil", "spain", "italy")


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
    """An address written under the name, with no "Contact" heading above it."""

    def find(self, header: Sequence[str]) -> Optional[str]:
        for text in header[:6]:
            parts = [p.strip() for p in text.split(",")]
            if (2 <= len(parts) <= 5 and len(text.split()) <= 10 and "|" not in text and "@" not in text
                    and parts[-1].casefold().rstrip(". ") in _COUNTRIES):
                return text
        return None
