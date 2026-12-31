"""Page-level layout: margin headings, reading order for the whole page, and layout marks."""
from typing import Sequence, List, Optional, Tuple

import pymupdf

from resume_agent.model.layout import Line, Segment
from resume_agent.parser.config import ParserSettings
from resume_agent.parser.headings import HeadingMatcher
from resume_agent.parser.reading_order import ReadingOrder
from resume_agent.parser.segments import SegmentOps


class HeadingRailDetector:
    """Headings stacked in a left margin, with all content to their right."""

    def __init__(self, settings: ParserSettings, headings: HeadingMatcher):
        self._settings, self._headings = settings, headings

    def detect(self, segs: List[Segment], body: float) -> Optional[Tuple[List[Segment], List[Segment]]]:
        """Returns (headings, other_segments) or None."""
        h, join = self._headings, SegmentOps.join
        if not segs:
            return None
        left = min(s.x0 for s in segs)
        column = sorted((s for s in segs if s.x0 - left < 4 and not s.table), key=lambda s: s.y0)
        merged = []  # (segment, parts): re-join wrapped headings
        for s in column:
            if merged:
                prev, parts = merged[-1]
                both = join(prev, s)
                if (s.y0 - prev.y1 < 0.8 * s.size and abs(s.size - prev.size) < 0.5
                        and h.heading_of(both.text) and s.size >= 1.15 * body):
                    merged[-1] = (both, parts + [s])
                    continue
            merged.append((s, [s]))
        start = next((i for i, (m, _) in enumerate(merged)
                      if h.heading_of(m.text, m.size, m.bold, body)), None)
        if start is None:
            return None
        rail = merged[start:]
        if len(rail) < 2 or not all(len(m.text.split()) <= 4 and (m.size >= 1.15 * body or m.bold)
                                    for m, _ in rail):
            return None
        named = sum(bool(h.heading_of(m.text, m.size, m.bold, body) or h.loose_heading(m.text))
                    for m, _ in rail)
        if named < 0.6 * len(rail) or any(m.text.rstrip().endswith(":") for m, _ in rail):
            return None  # "Project:", "Role:", company names: labels, not sections
        used = {id(p) for _, parts in rail for p in parts}
        edge, top = max(m.x1 for m, _ in rail), rail[0][0].y0
        rest = [s for s in segs if id(s) not in used]
        if any(s.cy >= top - 8 and s.x0 < edge + self._settings.min_gutter for s in rest):
            return None  # the left column holds content too
        return [m for m, _ in rail], rest


class PageLayout:
    """Reading order for a whole page."""

    def __init__(self, rails: HeadingRailDetector, reading_order: ReadingOrder):
        self._rails, self._order = rails, reading_order

    def arrange(self, segs: List[Segment], narrow: Sequence[float] = (),
                single_from: Optional[float] = None) -> List[Line]:
        if single_from is not None:  # a margin-date page: one column under its header
            head = [s for s in segs if s.cy < single_from]
            body = [s for s in segs if s.cy >= single_from]
            return self._order.order(head, (), narrow) + self._order.emit(body, ())
        sizes = sorted(s.size for s in segs if not s.table for _ in s.text.split())
        found = self._rails.detect(segs, sizes[len(sizes) // 2] if sizes else 10)
        if not found:
            return self._order.order(segs, (), narrow)
        rail, rest = found
        tops = [h.y0 - 8 for h in rail] + [float("inf")]
        lines = self._order.order([s for s in rest if s.cy < tops[0]], (), narrow)
        for i, h in enumerate(rail):
            lines.append(Line(text=h.text, size=h.size, bold=h.bold, bbox=(h.x0, h.y0, h.x1, h.y1),
                              stream=(), rail=True, src=h.src))
            band = [s for s in rest if tops[i] <= s.cy < tops[i + 1]]
            lines += self._order.order(band, (("band", i),), narrow)
        return lines


class LayoutMarker:
    """Ruled lines, shaded bars and spacing: clues that a line is a heading."""

    @staticmethod
    def mark(page, lines: List[Line]) -> None:
        """Set line.decor ("rule", "band" or "") and line.spaced (extra space above)."""
        rules, bands = [], []
        for d in page.get_drawings():
            fill = d.get("fill")
            shaded = fill is not None and min(fill) < 0.97  # not white
            for item in d["items"]:
                if item[0] == "l" and abs(item[1].y - item[2].y) < 1:
                    x0, x1 = sorted((item[1].x, item[2].x))
                    if x1 - x0 >= 30:
                        rules.append((x0, x1, item[1].y))
                elif item[0] == "re":
                    r = item[1]
                    if r.width >= 30 and r.height <= 4:  # a thick rule
                        rules.append((r.x0, r.x1, (r.y0 + r.y1) / 2))
                    elif shaded and r.width >= 30:
                        bands.append(r)
        previous, gaps = {}, []
        for ln in lines:
            above = previous.get(ln.stream)
            ln.gap = ln.bbox[1] - above.bbox[3] if above else None
            if ln.gap is not None and ln.gap > 0:
                gaps.append(ln.gap)
            previous[ln.stream] = ln
        usual = sorted(gaps)[len(gaps) // 2] if gaps else 0
        for ln in lines:
            x0, y0, x1, y1 = ln.bbox
            ln.spaced = ln.gap is not None and ln.gap > max(0.6 * ln.size, 1.8 * usual)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if any(r.contains(pymupdf.Point(cx, cy)) and r.height <= 3 * ln.size for r in bands):
                ln.decor = "band"
                continue
            for a, b, y in rules:
                under = (y0 - 4 <= y <= y1 + 0.8 * ln.size
                         and min(b, x1) - max(a, x0) >= 0.5 * (x1 - x0))
                beside = y0 <= y <= y1 and (0 <= x0 - b < 25 or 0 <= a - x1 < 25)
                if under or beside:
                    ln.decor = "rule"
                    break
