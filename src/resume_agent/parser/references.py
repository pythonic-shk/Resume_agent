"""Source references: remembering where every piece of text came from."""
from typing import Dict, Iterable, List, Sequence

from ..model.layout import Line
from ..model.source_reference import SourceReference
from .text import Text, refs_of_text


class ReferenceFactory:
    """Raw (page, block, line, bbox) tuples -> one SourceReference per PyMuPDF block."""

    @staticmethod
    def of_line(line: Line) -> list:
        return [(line.page, *x) for x in line.src]

    @staticmethod
    def of_texts(texts: Iterable) -> list:
        return [r for t in texts for r in refs_of_text(t)]

    @staticmethod
    def build(refs: Iterable) -> List[SourceReference]:
        """bbox covers only the words actually used."""
        blocks: Dict[tuple, dict] = {}
        for page, block, line, x0, y0, x1, y1 in refs:
            ref = blocks.setdefault((page, block), {"page_id": page, "block_id": block,
                                                    "line_ids": set(), "bbox": [x0, y0, x1, y1]})
            ref["line_ids"].add(line)
            b = ref["bbox"]
            ref["bbox"] = [min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)]
        return [SourceReference(page_id=r["page_id"], block_id=r["block_id"],
                                line_ids=sorted(r["line_ids"]), bbox=[round(v, 1) for v in r["bbox"]])
                for r in blocks.values()]


class ReferenceBook:
    """Which positions on the page each section was read from."""

    NOT_BODY = ("profile", "contact", "links")

    def __init__(self, used: Dict[str, list]):
        self._used = used

    @classmethod
    def from_content(cls, content) -> "ReferenceBook":
        """Taken before lines are split into items, while every line still knows its position."""
        return cls({name: content.headings.get(name, []) + ReferenceFactory.of_texts(lines)
                    for name, lines in content.lines.items()})

    def body_refs(self) -> set:
        """Positions of the body sections (jobs, summary, projects...): not contact details."""
        return {r for name, refs in self._used.items() if name not in self.NOT_BODY for r in refs}

    def of(self, name: str) -> list:
        return self._used.get(name, [])

    def add(self, name: str, refs: Sequence) -> None:
        self._used.setdefault(name, []).extend(refs)

    def for_section(self, name: str) -> List[SourceReference]:
        return ReferenceFactory.build(self._used.get(name, []))
