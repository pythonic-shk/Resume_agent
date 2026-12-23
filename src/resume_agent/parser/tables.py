"""Ruled tables: turn each one into a pseudo-segment, or into one record per row."""
from typing import List, Tuple

import pymupdf

from ..model.layout import Line, Segment
from .headings import HeadingMatcher
from .reading_order import ReadingOrder
from .segments import SegmentBuilder, SegmentOps


class RuledTableDetector:
    """find_tables can report grids that have no drawn borders; keep only the real ones."""

    @staticmethod
    def vertical_rules(page) -> list:
        """Vertical edges that are really drawn on the page: [(x, y0, y1)]."""
        edges = []
        for d in page.get_drawings():
            stroked = "s" in d["type"]
            for item in d["items"]:
                if item[0] == "l" and stroked and abs(item[1].x - item[2].x) < 1:
                    edges.append((item[1].x, *sorted((item[1].y, item[2].y))))
                elif item[0] == "re":
                    r = item[1]
                    if r.width <= 2:  # hairline drawn as a filled rectangle
                        edges.append((r.x0, r.y0, r.y1))
                    elif stroked:
                        edges += [(r.x0, r.y0, r.y1), (r.x1, r.y0, r.y1)]
        return edges

    @staticmethod
    def really_ruled(table, edges) -> bool:
        """Require two or more real vertical rules that cover at least half of the table height."""
        x0, y0, x1, y1 = table.bbox
        cover = {}
        for x, a, b in edges:
            if x0 - 2 <= x <= x1 + 2:
                inside = max(0, min(b, y1) - max(a, y0))
                cover[round(x)] = cover.get(round(x), 0) + inside
        return sum(n >= 0.5 * (y1 - y0) for n in cover.values()) >= 2

    def tables(self, page) -> list:
        rules = self.vertical_rules(page)
        found = page.find_tables(strategy="lines_strict").tables

        def one_line(t):  # a row of tags or pills, not a table
            return t.row_count == 1 and t.bbox[3] - t.bbox[1] < 26

        return [t for t in found if self.really_ruled(t, rules) and not one_line(t)]


class TableExtractor:
    def __init__(self, detector: RuledTableDetector, builder: SegmentBuilder,
                 reading_order: ReadingOrder, headings: HeadingMatcher):
        self._detector, self._builder = detector, builder
        self._order, self._headings = reading_order, headings

    def extract(self, page, words: List[Segment], path: tuple) -> Tuple[List[Segment], List[Segment]]:
        """Returns (table_segments, remaining_words)."""
        tables, used = [], set()
        for t_no, t in enumerate(self._detector.tables(page)):
            cells = []  # (row, col, words)
            for r, row in enumerate(t.rows):
                for c, box in enumerate(row.cells):
                    if box is None:  # merged cell
                        continue
                    rect = pymupdf.Rect(box)
                    inside = [w for w in words if id(w) not in used
                              and rect.contains(pymupdf.Point((w.x0 + w.x1) / 2, w.cy))]
                    used.update(id(w) for w in inside)
                    if inside:
                        cells.append((r, c, inside))
            if not cells:
                continue
            texts = {(r, c): [s.text for s in self._builder.make_segments(ws)] for r, c, ws in cells}
            is_layout = len(cells) < 2 or t.col_count < 2 or any(
                len(SegmentOps.group_rows(ws)) > 4 for _, _, ws in cells) or any(
                self._headings.heading_of(x) for v in texts.values() for x in v)
            out: List[Line] = []
            if is_layout:  # cells are containers: parse each one
                first = [(r, c) for r, c, _ in cells if r == cells[0][0]]
                header_row = len(first) > 1 and all(self._headings.heading_of(texts[k][0]) for k in first)
                if header_row:  # headings across the top: read down columns
                    cells.sort(key=lambda x: (x[1], x[0]))
                for r, c, ws in cells:
                    key = ("col", c) if header_row else ("cell", r, c)
                    out += self._order.order(self._builder.collapse_grids(self._builder.make_segments(ws)),
                                             path + (("t", t_no), key))
            else:  # data table: one record per row
                for r in sorted({r for r, _, _ in cells}):
                    vals = [" ".join(texts[(rr, c)]) for rr, c, _ in cells if rr == r]
                    ws = [w for rr, _, cw in cells if rr == r for w in cw]
                    box = (min(w.x0 for w in ws), min(w.y0 for w in ws),
                           max(w.x1 for w in ws), max(w.y1 for w in ws))
                    out.append(Line(text=" | ".join(vals), size=ws[0].size, bold=all(w.bold for w in ws),
                                    bbox=box, stream=path, src=[x for w in ws for x in w.src]))
            tables.append(Segment(x0=t.bbox[0], y0=t.bbox[1], x1=t.bbox[2], y1=t.bbox[3], table=out))
        return tables, [w for w in words if id(w) not in used]
