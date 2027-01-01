"""Recognises a postal location ("city, state, country" in any combination). Shared by the parser,
which files it under ``contact.address``, and the validator, which flags one left elsewhere.

The shape of the line says whether it could be an address; ``pycountry`` (countries and states) and
``geonamescache`` (cities) confirm that its parts are real places. Both work offline."""
import functools
import re
import unicodedata

import geonamescache
import pycountry

MIN_CITY_ALONE = 100_000  # a smaller town's name alone is too often an ordinary word
# names people write that the data sets do not carry
_ALIASES = ("usa", "u.s.a", "uk", "u.k", "uae", "england", "scotland", "wales", "korea", "south korea",
            "s.korea", "republic of korea", "russia", "vietnam", "taiwan", "new delhi", "orissa")
# two-letter codes count only in capitals: "Albany, NY" is a place, "react, js" is not
_CODES = frozenset("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH "
                   "NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC ON BC QC".split())


def _fold(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return " ".join(plain.casefold().split())


@functools.lru_cache(maxsize=None)
def _regions() -> frozenset:
    names = set(_ALIASES)
    for country in pycountry.countries:
        names |= {getattr(country, key, "") for key in ("name", "official_name", "common_name")}
    names |= {s.name for s in pycountry.subdivisions}
    return frozenset(_fold(n) for n in names if len(_fold(n)) > 2) | {"uk"}


@functools.lru_cache(maxsize=None)
def _cities() -> dict:
    """name (and Latin alternate names) -> largest population of a city so called."""
    found: dict = {}
    for city in geonamescache.GeonamesCache().get_cities().values():
        for name in [city["name"], *city.get("alternatenames", [])]:
            key = _fold(name)
            if len(key) > 3 and key.isprintable():
                found[key] = max(found.get(key, 0), city["population"])
    return found


class PlaceMatcher:
    _AREA = re.compile(r"^(?:greater\s+[\w .-]+?(?:\s+(?:metropolitan\s+)?area)?|[\w .-]+?\s+(?:bay|metro|metropolitan)\s+area)$",
                       re.I)
    _NOT_A_PLACE = re.compile(r"@|://|www\.|\b(?:university|institute|college|school|engineer|developer)\b", re.I)

    def clean(self, text: str) -> str:
        """The location without a label and stray separators: "Address: Pune, India ," ."""
        return re.sub(r"^(?:address|location)\s*[:\-]\s*", "", text.strip(), flags=re.I).strip(" ,;|·•")

    def is_place(self, text: str) -> bool:
        parts = self._parts(text)
        if parts is None:
            return bool(parts) or bool(self._AREA.match(self.clean(text)))
        if len(parts) == 1:
            return self._is_region(parts[0]) or _cities().get(_fold(parts[0]), 0) >= MIN_CITY_ALONE
        # the last part, or the one before it, must be real: localities are often unknown
        if self._is_region(parts[-1]) or parts[-1] in _CODES:
            return True
        return _fold(parts[-1]) in _cities() or (_fold(parts[0]) in _cities() and self._is_region(parts[-2]))

    def looks_like_address(self, text: str) -> bool:
        """The shape alone ("Somewhere, Elsewhere"), for the validator to flag what is not confirmed."""
        parts = self._parts(text)
        return bool(parts and len(parts) >= 2
                    and all(re.fullmatch(r"(?:[A-Z][\w.'-]*)(?:[ -][A-Z][\w.'-]*){0,2}", p) for p in parts))

    def _parts(self, text: str):
        """The comma-separated parts of a line that could be an address; ``None`` if it could not."""
        line = self.clean(text)
        if not line or len(line.split()) > 8 or self._NOT_A_PLACE.search(line) or self._AREA.match(line):
            return None
        parts = [p.strip(" .") for p in re.sub(r"[-\s]*\b\d{5,6}\b", "", line).split(",") if p.strip(" .")]
        return parts if 0 < len(parts) <= 5 and not any(ch.isdigit() for p in parts for ch in p) else None

    @staticmethod
    def _is_region(part: str) -> bool:
        return _fold(part) in _regions()
