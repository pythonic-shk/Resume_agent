"""Running headers, footers and "last updated" lines: page furniture, not resume content."""
import re
from typing import Dict, List, Optional, Sequence, Tuple

from resume_agent.model.layout import Line

_UPDATED = re.compile(r"^(?:last\s+)?updated(?:\s+on)?\s*:?\s*(?P<when>.*\b(?:19|20)\d\d)\.?$", re.I)
_DATE = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+(?:19|20)\d\d\b",
                   re.I)


class PageFurnitureFilter:
    """A line is furniture when it sits in the top or bottom margin and either repeats on another
    page (page numbers aside) or says when the resume was last updated."""

    MARGIN = 0.08  # share of the page height

    def split(self, lines: Sequence[Line], heights: Sequence[float]) -> Tuple[List[Line], Optional[str]]:
        """(the content lines, the "last updated" date if the document states one)."""
        margin = {id(l): self._zone(l, heights[l.page]) for l in lines}
        pages: Dict[tuple, set] = {}
        for l in lines:
            if margin[id(l)]:
                pages.setdefault((margin[id(l)], self._key(l.text)), set()).add(l.page)
        kept, updated, seen = [], None, set()
        marks = self._watermarks(lines, len(heights))
        for l in lines:
            if id(l) in marks:
                continue
            zone, text = margin[id(l)], l.text.strip()
            if not zone:
                kept.append(l)
                continue
            stated = _UPDATED.match(text)
            repeated = len(pages[(zone, self._key(text))]) > 1
            if repeated and zone == "top" and self._key(text) not in seen:
                seen.add(self._key(text))  # keep a running header once: it may be the name
                kept.append(l)
            elif repeated or stated or self._is_page_number(l, zone, len(heights)):
                found = stated["when"] if stated else _DATE.search(text)
                if found and not updated:
                    updated = found if isinstance(found, str) else found.group(0)
            else:
                kept.append(l)
        return kept, updated

    def _watermarks(self, lines: Sequence[Line], pages: int) -> set:
        """The same words at the same spot on every page: a watermark or stamp, not content."""
        if pages < 2:
            return set()
        spots: Dict[tuple, list] = {}
        for l in lines:
            if len(l.text.strip()) >= 6:
                spots.setdefault((self._key(l.text), round(l.bbox[0] / 5), round(l.bbox[1] / 5)), []).append(l)
        return {id(l) for found in spots.values() if len({l.page for l in found}) == pages
                and not self._zone(found[0], 842) for l in found}

    @staticmethod
    def _is_page_number(line: Line, zone: str, pages: int) -> bool:
        return pages > 1 and zone == "bottom" and line.text.strip() == str(line.page + 1)

    def _zone(self, line: Line, height: float) -> str:
        if line.bbox[3] >= height * (1 - self.MARGIN):
            return "bottom"
        return "top" if line.bbox[1] <= height * self.MARGIN else ""

    @staticmethod
    def _key(text: str) -> str:
        text = re.sub(r"\s*\|\s*\d{1,3}$", "", text.strip())  # a page number joined to the footer
        return re.sub(r"\d+", "#", " ".join(text.casefold().split()))
