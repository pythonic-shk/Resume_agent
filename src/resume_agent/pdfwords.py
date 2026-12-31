"""The words of a PDF page, shared by the parser and the validator so both split them alike.

Some documents place words with gaps too small for PyMuPDF to read as spaces, and a whole sentence
comes out as one "word". Such a word is split where the gap between two characters is clearly wider
than the rest.
"""
from typing import List, Optional

import pymupdf


class SpacedWordReader:
    MIN_LENGTH = 20  # shorter runs are left alone
    MIN_BREAKS = 3  # a sentence has several; an address or a long name does not
    GAP = 0.11  # of the font size

    def words(self, page, textpage=None) -> List[tuple]:
        """Like ``page.get_text("words")``, with run-together sentences split."""
        words = page.get_text("words", textpage=textpage)
        if textpage is not None or not any(len(w[4]) >= self.MIN_LENGTH for w in words):
            return words
        chars = [(c, s["size"]) for b in page.get_text("rawdict")["blocks"] for l in b.get("lines", [])
                 for s in l["spans"] for c in s["chars"] if c["c"].strip()]
        out = []
        for word in words:
            out += (self._split(word, chars) if len(word[4]) >= self.MIN_LENGTH else None) or [word]
        return out

    def _split(self, word: tuple, chars) -> Optional[List[tuple]]:
        box = pymupdf.Rect(word[:4])
        inside = [(c, size) for c, size in chars
                  if box.contains(pymupdf.Point((c["bbox"][0] + c["bbox"][2]) / 2,
                                                (c["bbox"][1] + c["bbox"][3]) / 2))]
        if "".join(c["c"] for c, _ in inside) != word[4]:
            return None  # ligatures or overlapping text: do not guess
        cuts = [i for i in range(1, len(inside))
                if inside[i][0]["bbox"][0] - inside[i - 1][0]["bbox"][2] > self.GAP * inside[i][1]]
        if len(cuts) < self.MIN_BREAKS:
            return None
        parts = []
        for a, b in zip([0] + cuts, cuts + [len(inside)]):
            piece = [c for c, _ in inside[a:b]]
            parts.append((piece[0]["bbox"][0], word[1], piece[-1]["bbox"][2], word[3],
                          "".join(c["c"] for c in piece)) + tuple(word[5:]))
        return parts
