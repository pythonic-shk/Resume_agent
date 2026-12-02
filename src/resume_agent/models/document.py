
from pydantic import Field
from typing import Optional, Tuple
from resume_agent.models.base import ResumeModel


class TextBlock(ResumeModel):
    """A text block extracted from a source document."""

    block_id: str
    page_number: int

    # Reading-order position within the page.
    block_index: int

    text: str

    # Bounding box: x0, y0, x1, y1 in PDF page coordinates.
    bbox: Optional[Tuple[float, float, float, float]] = None

    # PDF layout blocks are not always semantically paragraphs.
    block_type: str = "text"


class ParsedDocument(ResumeModel):
    """Text and provenance extracted from a PDF."""

    document_id: str
    source_filename: str
    page_count: int
    blocks: list[TextBlock] = Field(default_factory=list)

    parser_name: str = "pymupdf"
    parser_version: Optional[str] = None
