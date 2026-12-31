"""Getting words out of a PDF page."""
import re
import unicodedata
from abc import ABC, abstractmethod
from typing import List, Optional

import pymupdf

from resume_agent.pdfwords import SpacedWordReader
from resume_agent.model.layout import Segment
from resume_agent.parser.config import Vocabulary


class TextSource(ABC):
    """Where a page's words come from: its text layer, or OCR. Both give the same thing back,
    so the rest of the parser never needs to know which was used."""

    @abstractmethod
    def words(self, page) -> List[Segment]: ...


class WordExtractor:
    """Turns PyMuPDF words (or an OCR text page) into positioned, styled words."""

    def __init__(self, vocab: Vocabulary):
        self._vocab = vocab

    @staticmethod
    def small_boxes(page) -> list:
        """Outlines or fills of tags and pills: small enough to hold a few words."""
        boxes = []
        for d in page.get_drawings():
            r = d["rect"]
            if 8 <= r.width <= 200 and 5 <= r.height <= 22 and (d.get("fill") or d.get("color")):
                boxes.append(r)
        return boxes

    def extract(self, page, textpage=None) -> List[Segment]:
        spans = []
        for b in page.get_text("dict", textpage=textpage)["blocks"]:
            for ln in b.get("lines", []):
                spans += ln["spans"]
        words: List[Segment] = []
        boxes = self.small_boxes(page) if textpage is None else []
        for x0, y0, x1, y1, text, block_id, line_id, _ in SpacedWordReader().words(page, textpage):
            text = re.sub(r"[\ue000-\uf0a6\uf0a8-\uf0b6\uf0b8-\uf8ff]", "", text)  # icon glyphs
            c = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
            s = next((s for s in spans if pymupdf.Rect(s["bbox"]).contains(c)), None)
            text = unicodedata.normalize("NFKC", text) if text else text
            if not text or (s and self._vocab.icon_font.search(s["font"]) and not self._vocab.bullet.match(text)):
                continue
            if textpage is not None:  # OCR: clean up boxes and icon noise
                text = re.sub(r"[\[\]{}]", "|", text)
                if not re.search(r"[^\W_]|[|&•—–-]", text):
                    continue
            size = s["size"] if s else y1 - y0
            bold = bool(s and (s["flags"] & 16 or "bold" in s["font"].lower()))
            if textpage is not None:
                size, bold = 10.0, False
            if textpage is None:  # [text](url) -> text
                text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text) or text
            inside = [i for i, r in enumerate(boxes, 1) if r.contains(c) and r.height < 2.2 * (y1 - y0)]
            words.append(Segment(
                x0=x0, y0=y0, x1=x1, y1=y1, text=text, size=size, bold=bold,
                src=[(block_id, line_id, x0, y0, x1, y1)],
                box=min(inside, key=lambda i: boxes[i - 1].width * boxes[i - 1].height) if inside else 0))
        return words


class NativeTextSource(TextSource):
    """A page with a real text layer."""

    def __init__(self, extractor: WordExtractor):
        self._extractor = extractor

    def words(self, page) -> List[Segment]:
        return self._extractor.extract(page)


class ScannedPageDetector:
    """A page with (almost) no text but an image is a scan."""

    @staticmethod
    def is_scanned(page) -> bool:
        return len(page.get_text("words")) < 10 and bool(page.get_images())
