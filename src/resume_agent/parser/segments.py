"""Building segments: pieces of text on one baseline, and merging the ones that belong together."""
import re
from typing import Sequence, List

from resume_agent.model.layout import Segment
from resume_agent.parser.config import ParserSettings, Vocabulary
from resume_agent.parser.headings import HeadingMatcher


class SegmentOps:
    """Stateless helpers on segments."""

    @staticmethod
    def group_rows(segs: List[Segment]) -> List[List[Segment]]:
        rows: List[List[Segment]] = []
        for s in sorted(segs, key=lambda s: (s.cy, s.x0)):
            if rows and abs(rows[-1][0].cy - s.cy) < 0.5 * min(s.size, rows[-1][0].size):
                rows[-1].append(s)
            else:
                rows.append([s])
        return [sorted(r, key=lambda s: s.x0) for r in rows]

    @staticmethod
    def join(a: Segment, b: Segment, sep: str = " ") -> Segment:
        return Segment(x0=min(a.x0, b.x0), y0=min(a.y0, b.y0), x1=max(a.x1, b.x1), y1=max(a.y1, b.y1),
                       text=a.text + sep + b.text,
                       size=max((a, b), key=lambda s: len(s.text)).size, bold=a.bold and b.bold,
                       src=a.src + b.src, box=a.box if a.box == b.box else 0)


class SegmentBuilder:
    def __init__(self, settings: ParserSettings, vocab: Vocabulary, headings: HeadingMatcher):
        self._settings, self._vocab, self._headings = settings, vocab, headings
        self._ops = SegmentOps

    @property
    def min_gutter(self) -> float:
        return self._settings.min_gutter

    def column_edges(self, rows) -> List[float]:
        """x positions where 4+ rows have a word starting after a clear space."""
        starts = [b.x0 for row in rows for a, b in zip(row, row[1:])
                  if b.x0 - a.x1 >= self._settings.min_gutter]
        return [x for x in starts if sum(abs(x - y) < 1.5 for y in starts) >= 4]

    def make_segments(self, words: List[Segment], forced: Sequence[float] = ()) -> List[Segment]:
        gutter, bullet = self._settings.min_gutter, self._vocab.bullet
        segs: List[Segment] = []
        rows = self._ops.group_rows(words)
        edges = self.column_edges(rows)
        for row in rows:
            cur = row[0]
            for w in row[1:]:
                gap = w.x0 - cur.x1
                at_edge = gap >= gutter and any(abs(w.x0 - x) < 1.5 for x in edges)
                at_edge = at_edge or (gap > 0 and any(abs(w.x0 - x) < 1 for x in forced))
                if cur.box != w.box:  # two different tags, or a tag and plain text
                    join_words = False
                elif cur.box:  # inside one tag: always one piece
                    join_words = True
                else:
                    join_words = bullet.match(cur.text) or (gap <= self._settings.seg_gap * cur.size
                                                            and not at_edge)
                if join_words:
                    cur = self._ops.join(cur, w)
                else:
                    segs.append(cur)
                    cur = w
            segs.append(cur)
        return segs

    def collapse_grids(self, segs: List[Segment]) -> List[Segment]:
        """Borderless tables with 3+ columns: merge each row into one wide segment,
        so it cannot be mistaken for page columns."""
        def cells(row):
            ok = len(row) >= 3 and all(
                not s.table and len(s.text.split()) <= 5 and not self._headings.heading_of(s.text)
                for s in row)
            return [s.x0 for s in row] if ok else None

        out, run = [], []
        for row in self._ops.group_rows(segs) + [[]]:
            xs = cells(row) if row else None
            prev = cells(run[-1]) if run else None
            if xs and prev and len(xs) == len(prev) and all(abs(a - b) < 6 for a, b in zip(xs, prev)):
                run.append(row)
                continue
            if len(run) >= 2:
                for r in run:
                    cur = r[0]
                    for s in r[1:]:
                        cur = self._ops.join(cur, s, " | ")
                    out.append(cur)
            else:
                out += [s for r in run for s in r]
            run = [row] if xs else []
            if not xs:
                out += row
        return out

    def join_split_dates(self, segs: List[Segment]) -> List[Segment]:
        """A range written over two lines in a margin, "May 2019 -" above "July 2019"."""
        date = self._vocab.date
        out, used = list(segs), set()
        for first in segs:
            if not re.fullmatch(rf"(?:{date})\s*[-–—]", first.text, re.I):
                continue
            below = [s for s in segs if id(s) not in used and s is not first and not s.table
                     and 0 < s.y0 - first.y0 < 2 * first.size and s.x0 < first.x1 and s.x1 > first.x0
                     and re.fullmatch(rf"(?:{date})|present|current", s.text, re.I)]
            if below:
                second = min(below, key=lambda s: s.y0)
                used.add(id(second))
                first.text = f"{first.text} {second.text}"
                first.x0, first.x1 = min(first.x0, second.x0), max(first.x1, second.x1)
                first.src = first.src + second.src
        return [s for s in out if id(s) not in used]

    def merge_date_rail(self, segs: List[Segment]) -> List[Segment]:
        """Join each margin date with the title/company on the same baseline."""
        date_range, date = self._vocab.layout_date_range, self._vocab.date

        def is_date(seg):
            return not seg.table and bool(date_range.fullmatch(seg.text)
                                          or re.fullmatch(date, seg.text, re.I))

        rows = self._ops.group_rows(segs)
        starts = [(row, i) for row in rows for i, seg in enumerate(row[:-1]) if is_date(seg)]
        out = []
        for row in rows:
            cut = next((i for r, i in starts if r is row and
                        sum(abs(r2[i2].x0 - row[i].x0) < 4 for r2, i2 in starts) >= 2), None)
            if cut is None or any(s.table for s in row[cut:]):
                out += row
                continue
            merged = row[cut]
            for seg in row[cut + 1:]:
                merged = self._ops.join(merged, seg, " | ")
            out += row[:cut] + [merged]
        return out

    def merge_label_values(self, segs: List[Segment]) -> List[Segment]:
        """"Computer languages   C++" with right-aligned labels and left-aligned values."""
        def pair(a, b):  # two consecutive two-cell rows line up
            return (abs(a[0].x1 - b[0].x1) < 2 and abs(a[1].x0 - b[1].x0) < 2
                    and b[0].y0 - a[0].y1 < 2 * a[0].size)

        out, run = [], []
        for row in self._ops.group_rows(segs) + [[]]:
            ok = (len(row) == 2 and not (row[0].table or row[1].table)
                  and len(row[0].text.split()) <= 4 and row[1].x0 - row[0].x1 < 40)
            if ok and run and pair(run[-1], row):
                run.append(row)
                continue
            # ragged left edges prove the labels are right-aligned
            if len(run) >= 3 and max(r[0].x0 for r in run) - min(r[0].x0 for r in run) > 8:
                out += [self._ops.join(a, b, " " if a.text.endswith(":") else ": ") for a, b in run]
            else:
                out += [s for r in run for s in r]
            run = [row] if ok else []
            if not ok:
                out += row
        return out
