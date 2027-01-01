"""Reading the PDF at the positions a section cites."""
import io
from abc import ABC, abstractmethod
from pathlib import Path
from urllib.parse import unquote
from typing import Dict, List, Optional, Sequence, Set, Tuple

import pymupdf
from pydantic import BaseModel, Field

from resume_agent.pdfwords import SpacedWordReader
from resume_agent.model.source_reference import SourceReference
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.normalizer import TextNormalizer


class SourceText(BaseModel):
    """The words found at a set of references."""

    tokens: List[str] = Field(default_factory=list)
    verifiable: bool = True
    reason: Optional[str] = None  # why it is not verifiable


class PageLine(BaseModel):
    text: str
    top: float
    bottom: float
    size: float
    x0: float = 0.0


class SourceTextProvider(ABC):
    """Everything the validator needs to know about the PDF. A fake one makes tests need no PDF."""

    @abstractmethod
    def read(self, references: Sequence[SourceReference]) -> SourceText: ...

    @abstractmethod
    def page_count(self) -> int: ...

    @abstractmethod
    def page_size(self, page_id: int) -> Tuple[float, float]: ...

    @abstractmethod
    def has_text_layer(self, page_id: int) -> bool: ...

    @abstractmethod
    def lines_in_block(self, page_id: int, block_id: int) -> Set[int]:
        """Line numbers PyMuPDF knows for a block (empty if the block does not exist)."""

    def coverage(self, references: Sequence[SourceReference]) -> Optional[float]:
        """Share of the words on the text pages that lie inside some reference; None if unknown."""
        return None

    def page_lines(self, page_id: int) -> List[PageLine]:
        """The page's text lines with their position and font size (empty if unknown)."""
        return []

    def hidden_words(self, page_id: int) -> List[Tuple[str, Tuple[float, float, float, float]]]:
        """Text the word list loses but the page still holds, with its box."""
        return []

    def link_targets(self, page_id: int) -> List[str]:
        """The addresses the page's hyperlinks open."""
        return []

    def page_text(self, page_id: int) -> str:
        return ""

    def hidden_text(self, page_id: int) -> List[str]:
        """Text on the page that a reader cannot see."""
        return []

    def overlapping_words(self, page_id: int) -> List[str]:
        return []

    def clipped_words(self, page_id: int) -> List[str]:
        return []

    def ocr_confidence(self, page_id: int) -> Optional[float]:
        """Mean word confidence for a scanned page; ``None`` if the page has its own text."""
        return None

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class PdfSourceTextProvider(SourceTextProvider):
    """Reads words with PyMuPDF. A word belongs to a reference when its centre is inside the box.

    Hidden hyperlinks (an address behind a word such as "LinkedIn") are part of the text under a
    box, because the parser reads them as contact details.
    """

    def __init__(self, path, settings: ValidatorSettings, normalizer: TextNormalizer):
        self._doc = pymupdf.open(str(path))
        self._settings, self._normalizer = settings, normalizer
        self._words: Dict[int, list] = {}
        self._links: Dict[int, list] = {}

    # ------------------------------------------------------------------ pages
    def page_count(self) -> int:
        return len(self._doc)

    def page_size(self, page_id: int) -> Tuple[float, float]:
        rect = self._doc[page_id].rect
        return rect.width, rect.height

    def _page_words(self, page_id: int) -> list:
        if page_id not in self._words:
            self._words[page_id] = SpacedWordReader().words(self._doc[page_id])
        return self._words[page_id]

    def has_text_layer(self, page_id: int) -> bool:
        """A page with (almost) no text but an image is a scan."""
        page = self._doc[page_id]
        return not (len(self._page_words(page_id)) < 10 and bool(page.get_images()))

    def lines_in_block(self, page_id: int, block_id: int) -> Set[int]:
        return {w[6] for w in self._page_words(page_id) if w[5] == block_id}

    # ------------------------------------------------------------------ text under references
    def read(self, references: Sequence[SourceReference]) -> SourceText:
        pages = self.page_count()
        refs = [r for r in references if 0 <= r.page_id < pages]
        if not refs:
            return SourceText(verifiable=False, reason="no valid reference")
        if any(not self.has_text_layer(r.page_id) for r in refs):
            return SourceText(verifiable=False, reason="scanned page: no text layer to compare with")
        slack, seen, tokens = self._settings.bbox_tolerance, set(), []
        for ref in refs:
            x0, y0, x1, y1 = ref.bbox
            box = pymupdf.Rect(x0 - slack, y0 - slack, x1 + slack, y1 + slack)
            for n, w in enumerate(self._page_words(ref.page_id)):
                key = (ref.page_id, n)
                if key not in seen and box.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)):
                    seen.add(key)
                    tokens += self._normalizer.tokens(w[4])
            for uri, rect in self._page_links(ref.page_id):
                key = (ref.page_id, "link", uri, tuple(rect))
                if key not in seen and self._beside(box, rect):
                    seen.add(key)
                    tokens += self._normalizer.tokens(uri)
            for word, rect in self.hidden_words(ref.page_id):
                key = (ref.page_id, "hidden", word, rect)
                if key not in seen and box.contains(pymupdf.Point((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)):
                    seen.add(key)
                    tokens += self._normalizer.tokens(word)
        return SourceText(tokens=tokens + self._spaced_words(tokens))

    ICON_GAP = 30.0  # points

    def _beside(self, box, rect) -> bool:
        """A link is under the box, or is an icon just before it on the same row: the icon glyph is
        not text, so the cited line starts after it."""
        x, y = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
        if box.contains(pymupdf.Point(x, y)):
            return True
        icon = rect[2] - rect[0] <= self.ICON_GAP
        return icon and box.y0 <= y <= box.y1 and 0 <= box.x0 - rect[2] <= self.ICON_GAP

    @staticmethod
    def _spaced_words(tokens: List[str]) -> List[str]:
        """"w", "e", "b" on the page also vouch for "web"."""
        words, run = [], ""
        for token in tokens + [""]:
            if len(token) == 1 and token.isalpha():
                run += token
                continue
            if len(run) >= 3:
                words.append(run)
            run = ""
        return words

    def link_targets(self, page_id: int) -> List[str]:
        return [unquote(link["uri"]) for link in self._doc[page_id].get_links() if link.get("uri")]

    def page_text(self, page_id: int) -> str:
        return self._doc[page_id].get_text()

    def hidden_text(self, page_id: int) -> List[str]:
        page = self._doc[page_id]
        pictures = [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
        scanned = any(r.get_area() > 0.8 * page.rect.get_area() for r in pictures)  # has an OCR text layer
        dark = [d["rect"] for d in page.get_drawings() if d.get("fill") and sum(d["fill"]) < 2.7]
        found = []
        for span in page.get_texttrace():
            text = "".join(chr(c[0]) for c in span["chars"]).strip()
            if len(text) < 3:
                continue
            box = pymupdf.Rect(span["bbox"])
            middle = pymupdf.Point((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2)
            white = (all(c > 0.95 for c in span["color"])
                     and not any(r.contains(middle) for r in dark + pictures))
            invisible = span["type"] == 3 or span.get("opacity", 1) == 0
            if (invisible and not scanned) or span["size"] < 1.5 or white:
                found.append(text)
        return found

    def overlapping_words(self, page_id: int) -> List[str]:
        words = sorted(self._doc[page_id].get_text("words"), key=lambda w: w[1])
        found = []
        for i, a in enumerate(words):
            box = pymupdf.Rect(a[:4])
            for b in words[i + 1:]:
                if b[1] > a[3]:
                    break
                shared = box & pymupdf.Rect(b[:4])
                union = box.get_area() + pymupdf.Rect(b[:4]).get_area() - shared.get_area()
                if a[4] != b[4] and not shared.is_empty and union and shared.get_area() / union > 0.5:
                    found.append(f"{a[4]} / {b[4]}")
        return found

    def clipped_words(self, page_id: int) -> List[str]:
        page = self._doc[page_id]
        edge = page.rect + (-1, -1, 1, 1)
        return [w[4] for w in page.get_text("words", flags=0) if not edge.contains(pymupdf.Rect(w[:4]))
                and edge.intersects(pymupdf.Rect(w[:4]))]

    def ocr_confidence(self, page_id: int) -> Optional[float]:
        page = self._doc[page_id]
        if page.get_text().strip():
            return None
        try:
            import pytesseract
            from PIL import Image
            picture = Image.open(io.BytesIO(page.get_pixmap(dpi=200).tobytes("png")))
            data = pytesseract.image_to_data(picture, output_type=pytesseract.Output.DICT)
        except Exception:  # no OCR engine here: nothing can be said
            return None
        scores = [float(c) for c, t in zip(data["conf"], data["text"]) if t.strip() and float(c) >= 0]
        return sum(scores) / len(scores) if scores else None

    def page_lines(self, page_id: int) -> List[PageLine]:
        lines = []
        for block in self._doc[page_id].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(s["text"] for s in line["spans"]).strip()
                if text:
                    lines.append(PageLine(text=text, top=line["bbox"][1], bottom=line["bbox"][3],
                                          size=max(s["size"] for s in line["spans"]), x0=line["bbox"][0]))
        return lines

    def hidden_words(self, page_id: int) -> List[Tuple[str, Tuple[float, float, float, float]]]:
        """A "www" drawn with no width before ".example.com" (some icon fonts)."""
        found = []
        for block in self._doc[page_id].get_text("dict")["blocks"]:
            spans = [s for line in block.get("lines", []) for s in line["spans"]]
            found += [("www", tuple(second["bbox"])) for first, second in zip(spans, spans[1:])
                      if first["text"].rstrip().endswith("www") and second["text"].startswith(".")]
        return found

    def coverage(self, references: Sequence[SourceReference]) -> Optional[float]:
        slack, total, inside = self._settings.bbox_tolerance, 0, 0
        for page_id in range(self.page_count()):
            if not self.has_text_layer(page_id):
                continue
            boxes = [pymupdf.Rect(x0 - slack, y0 - slack, x1 + slack, y1 + slack)
                     for x0, y0, x1, y1 in (r.bbox for r in references if r.page_id == page_id)]
            for w in self._page_words(page_id):
                if not self._normalizer.tokens(w[4]):  # bullets and rules are not text
                    continue
                centre = pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)
                total += 1
                inside += any(box.contains(centre) for box in boxes)
        return inside / total if total else None

    def _page_links(self, page_id: int) -> list:
        if page_id not in self._links:
            self._links[page_id] = [(l["uri"], tuple(l["from"])) for l in self._doc[page_id].get_links()
                                    if l.get("uri")]
        return self._links[page_id]

    def close(self) -> None:
        self._doc.close()
