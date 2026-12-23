"""Reading the PDF at the positions a section cites."""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

import pymupdf
from pydantic import BaseModel, Field

from resume_agent.model.source_reference import SourceReference
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.normalizer import TextNormalizer


class SourceText(BaseModel):
    """The words found at a set of references."""

    tokens: List[str] = Field(default_factory=list)
    verifiable: bool = True
    reason: Optional[str] = None  # why it is not verifiable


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
            self._words[page_id] = self._doc[page_id].get_text("words")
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
                if key not in seen and box.contains(pymupdf.Point((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)):
                    seen.add(key)
                    tokens += self._normalizer.tokens(uri)
        return SourceText(tokens=tokens)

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
