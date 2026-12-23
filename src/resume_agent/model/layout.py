"""Geometry the parser works with while it reads a page.

These replace the two dataclasses of the old single-file parser. They are internal to
parsing (they never appear in the output JSON) but are validated like every other model.
"""
from typing import List, Optional, Tuple

from pydantic import BaseModel, Field

# (block_id, line_id, x0, y0, x1, y1) of a PyMuPDF word
WordSource = Tuple[int, int, float, float, float, float]


class Line(BaseModel):
    """One line of text in reading order."""

    text: str
    size: float
    bold: bool
    bbox: Tuple[float, float, float, float]
    stream: tuple = ()  # which column / cell the line came from
    page: int = 0
    rail: bool = False  # sits in a margin column of headings
    decor: str = ""  # "rule" or "band" drawn next to the line
    spaced: bool = False  # clearly more space above than usual
    gap: Optional[float] = None
    src: List[WordSource] = Field(default_factory=list)


class Segment(BaseModel):
    """A run of text on one baseline with no large gap, or a whole ruled table."""

    x0: float
    y0: float
    x1: float
    y1: float
    text: str = ""
    size: float = 10.0
    bold: bool = False
    table: List[Line] = Field(default_factory=list)  # lines produced by a table
    src: List[WordSource] = Field(default_factory=list)
    box: int = 0  # id of the small drawn box (tag/pill) around it

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2
