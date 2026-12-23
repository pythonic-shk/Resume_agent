"""Reading scanned pages with PyMuPDF's built-in OCR (needs Tesseract and its language data)."""
import re
from typing import Any, List

import pymupdf
from pydantic import BaseModel, ConfigDict, Field

from ..model.layout import Segment
from .config import ParserSettings
from .words import TextSource, WordExtractor


class MarginReading(BaseModel):
    """The zoomed second reading of a page's header and footer."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    text: str
    areas: List[Any] = Field(default_factory=list)  # pymupdf.Rect
    words: List[Segment] = Field(default_factory=list)


class OcrTextSource(TextSource):
    """OCR a scanned page. Columns are read a second time, each on its own, so that Tesseract
    cannot mix up neighbouring lines of different columns."""

    def __init__(self, settings: ParserSettings, extractor: WordExtractor):
        self._settings, self._extractor = settings, extractor

    def textpage(self, page):
        return page.get_textpage_ocr(dpi=self._settings.ocr_dpi, full=True,
                                     language=self._settings.ocr_language)

    def words(self, page) -> List[Segment]:
        first = self._extractor.extract(page, self.textpage(page))
        areas = self.columns(page, first)
        # header and footer keep the first reading (large names read best that way)
        words = [w for w in first
                 if not any(a.contains(pymupdf.Point((w.x0 + w.x1) / 2, w.cy)) for a in areas)]
        for n, area in enumerate(areas, 1):
            with pymupdf.open() as doc:  # same page size, so coordinates still match
                part = doc.new_page(width=page.rect.width, height=page.rect.height)
                part.insert_image(area, pixmap=page.get_pixmap(dpi=self._settings.ocr_dpi, clip=area),
                                  keep_proportion=False)
                found = self._extractor.extract(part, self.textpage(part))
            for w in found:  # keep block ids unique across the areas
                w.src = [(n * 1000 + b, *rest) for b, *rest in w.src]
            words += found
        return words

    @staticmethod
    def columns(page, words: List[Segment]) -> list:
        """Find a column gap in a first OCR pass. Returns the left and right column
        areas, or [] for a page without clear columns."""
        r = page.rect
        best = None  # (height, x, top, bottom)
        x = r.x0 + 0.25 * r.width
        while x < r.x0 + 0.75 * r.width:
            crossing = sorted((w for w in words if w.x0 < x + 4 and w.x1 > x - 4), key=lambda w: w.y0)
            edges = [(r.y0, r.y0)] + [(w.y0, w.y1) for w in crossing] + [(r.y1, r.y1)]
            covered = r.y0
            for y0, y1 in edges:
                top, bottom = covered, y0
                covered = max(covered, y1)
                sides = [sum(top <= w.y0 < bottom and side(w) for w in words)
                         for side in (lambda w: w.x1 <= x, lambda w: w.x0 >= x)]
                if min(sides) >= 15 and (best is None or bottom - top > best[0]):
                    best = (bottom - top, x, top, bottom)
            x += 3
        if best is None or best[0] < 0.3 * r.height:
            return []
        _, x, top, bottom = best
        inside = [w for w in words if top <= w.y0 < bottom]
        # start where both columns have begun; anything higher is page header
        top = max(min(w.y0 for w in inside if w.x1 <= x), min(w.y0 for w in inside if w.x0 >= x)) - 4
        return [pymupdf.Rect(r.x0, top, x, bottom), pymupdf.Rect(x, top, r.x1, bottom)]


class OcrSizeEstimator:
    """OCR has no font sizes: judge them from the width of each character."""

    @staticmethod
    def estimate(segs: List[Segment]) -> List[Segment]:
        def width(s):
            return (s.x1 - s.x0) / len(s.text) / (1.25 if s.text.isupper() else 1)

        usable = [s for s in segs if len(s.text) >= 4 and not s.table]
        if not usable:
            return segs
        usual = sorted(width(s) for s in usable)[len(usable) // 2]
        for s in segs:
            ratio = width(s) / usual if len(s.text) >= 4 and "|" not in s.text else 1
            s.size = float(round(10 * ratio)) if ratio >= 1.25 else 10.0
        return segs


class MarginReader:
    """Contact details are often tiny. Find where the first pass saw web or mail addresses near
    the top or bottom, and read just that area again, zoomed in."""

    def __init__(self, settings: ParserSettings, ocr: OcrTextSource, extractor: WordExtractor):
        self._settings, self._ocr, self._extractor = settings, ocr, extractor

    def read(self, page) -> MarginReading:
        r = page.rect
        words = page.get_text("words", textpage=self._ocr.textpage(page))
        areas = []
        for top, bottom in ((r.y0, r.y0 + 0.18 * r.height), (r.y1 - 0.1 * r.height, r.y1)):
            hits = [w for w in words if top <= w[1] < bottom
                    and re.search(r"@|\w\.(com|io|co|net|org|in)\b", w[4])]
            if hits:
                areas.append(pymupdf.Rect(max(r.x0, min(w[0] for w in hits) - 10), top,
                                          r.x1, min(bottom, max(w[3] for w in hits) + 12)))
        text, found = [], []
        for n, clip in enumerate(areas):
            with pymupdf.open() as doc:  # same page size, so coordinates still match
                part = doc.new_page(width=r.width, height=r.height)
                part.insert_image(clip, pixmap=page.get_pixmap(matrix=pymupdf.Matrix(6, 6), clip=clip),
                                  keep_proportion=False)
                textpage = part.get_textpage_ocr(dpi=432, full=True, language=self._settings.ocr_language)
                text.append(part.get_text("text", textpage=textpage))
                for w in self._extractor.extract(part, textpage):
                    w.src = [(9000 + n * 100 + b, *rest) for b, *rest in w.src]
                    found.append(w)
        return MarginReading(text="\n".join(text), areas=areas, words=found)
