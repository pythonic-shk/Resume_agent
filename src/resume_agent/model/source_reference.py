"""Where a piece of parsed text sits in the PDF."""
from typing import List

from pydantic import BaseModel, ConfigDict, Field


class SourceReference(BaseModel):
    """One PyMuPDF block that a section was read from.

    ``block_id`` and ``line_ids`` are the ``block_no`` / ``line_no`` of
    ``page.get_text("words")``; ``bbox`` covers only the words actually used.
    """

    model_config = ConfigDict(extra="forbid")

    page_id: int = Field(ge=0, description="Zero-based page number")
    block_id: int = Field(ge=0)
    line_ids: List[int] = Field(min_length=1)
    bbox: List[float] = Field(min_length=4, max_length=4, description="x0, y0, x1, y1 in PDF points")
