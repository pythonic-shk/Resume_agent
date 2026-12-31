"""Reading every page of a document into lines, with OCR where a page is a scan."""
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from resume_agent.model.layout import Line
from resume_agent.parser.column_edges import MarginLabelMerger, NarrowGutterFinder
from resume_agent.parser.ocr import MarginReader, MarginReading, OcrSizeEstimator
from resume_agent.parser.page_furniture import PageFurnitureFilter
from resume_agent.parser.page_layout import LayoutMarker, PageLayout
from resume_agent.parser.segments import SegmentBuilder
from resume_agent.parser.tables import TableExtractor
from resume_agent.parser.words import ScannedPageDetector, TextSource


class DocumentLines(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    lines: List[Line] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    margins: Dict[int, MarginReading] = Field(default_factory=dict)  # page -> zoomed header/footer
    last_updated: Optional[str] = None


class PageReader:
    def __init__(self, native: TextSource, ocr: TextSource, builder: SegmentBuilder,
                 tables: TableExtractor, layout: PageLayout):
        self._native, self._ocr = native, ocr
        self._builder, self._tables, self._layout = builder, tables, layout
        self._gutters, self._margin_labels = NarrowGutterFinder(builder.min_gutter), MarginLabelMerger()

    def read(self, page, number: int) -> List[Line]:
        scanned = ScannedPageDetector.is_scanned(page)
        words = (self._ocr if scanned else self._native).words(page)
        tables, words = self._tables.extract(page, words, ())
        edges = [] if scanned else self._gutters.edges(words, page.rect.width)
        segs = self._builder.make_segments(words, edges) if words else []
        if scanned:
            segs = OcrSizeEstimator.estimate(segs)
        lines = self._layout.arrange(self._builder.collapse_grids(
            self._builder.merge_label_values(
                self._builder.merge_date_rail(self._margin_labels.apply(
                    self._builder.join_split_dates(segs + tables), page.rect.width)))), edges, self._margin_labels.single_from)
        LayoutMarker.mark(page, lines)
        for ln in lines:
            ln.page = number
        return lines


class DocumentReader:
    def __init__(self, pages: PageReader, margins: MarginReader,
                 furniture: Optional[PageFurnitureFilter] = None):
        self._pages, self._margins = pages, margins
        self._furniture = furniture or PageFurnitureFilter()

    def read(self, doc) -> DocumentLines:
        result = DocumentLines()
        for i, page in enumerate(doc):
            try:
                got = self._pages.read(page, i)
                if ScannedPageDetector.is_scanned(page):
                    result.margins[i] = self._margins.read(page)
                    result.warnings.append(f"page {i + 1}: read by OCR, check names, numbers and links")
            except RuntimeError as error:  # Tesseract or its language data missing
                result.warnings.append(f"page {i + 1}: OCR failed ({error})")
                got = []
            if not got:
                result.warnings.append(f"page {i + 1}: no text found")
            result.lines += got
        result.lines, result.last_updated = self._furniture.split(result.lines, [p.rect.height for p in doc])
        return result
