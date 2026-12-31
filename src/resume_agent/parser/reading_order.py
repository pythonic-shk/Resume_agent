"""Finding columns and putting the text of a page into human reading order."""
from typing import Sequence, List, Tuple

from resume_agent.model.layout import Line, Segment
from resume_agent.parser.config import ParserSettings, Vocabulary
from resume_agent.parser.headings import HeadingMatcher
from resume_agent.parser.segments import SegmentBuilder, SegmentOps



class ColumnClassifier:
    """Is the gap between two blocks of text a column gutter, or something else?

    "columns"  two independent columns          "rows"    read across, row by row
    "labels"   headings in a left margin
    """

    def __init__(self, vocab: Vocabulary, headings: HeadingMatcher):
        self._vocab, self._headings = vocab, headings

    def classify(self, left: List[Segment], right: List[Segment]) -> str:
        v, h = self._vocab, self._headings
        aligned = lambda a, b: sum(any(abs(s.cy - o.cy) < 4 for o in b) for s in a) / len(a)
        if (sum(s.text.endswith(":") for s in left) / len(left) >= 0.6  # "Role:", "Project:"
                and aligned(left, right) >= 0.8):
            return "rows"
        if (aligned(right, left) >= 0.8 and all(len(s.text.split()) <= 6 for s in right)
                and max(s.x1 for s in right) - min(s.x1 for s in right) <= 4):
            return "rows"
        listed = lambda side: sum(bool(v.bullet.match(s.text[:1]) or v.email.search(s.text)
                                       or v.url.search(s.text) or v.phone.search(s.text))
                                  for s in side)
        if (all(listed([s for s in side]) >= 0.8 * len(side) for side in (left, right))
                or (listed(left) >= 2 and aligned(left, right) >= 0.8)):
            return "columns"
        heads = lambda side: sum(bool(h.heading_of(s.text, s.size, s.bold)) for s in side)
        for a, b in ((left, right), (right, left)):
            if sum(bool(v.meta.match(s.text)) for s in a) / len(a) >= 0.8 and aligned(a, b) >= 0.8:
                return "rows"  # right-aligned dates, or a date rail
        if heads(left) / len(left) >= 0.7 and not heads(right):
            return "labels"  # headings in a left margin column
        short = lambda side: sorted(len(s.text.split()) for s in side)[len(side) // 2] <= 4
        if (not heads(left) and not heads(right) and short(left) and short(right)
                and aligned(left, right) >= 0.8 and aligned(right, left) >= 0.8):
            return "rows"  # borderless table
        return "columns"


class ColumnCandidateFinder:
    """Every vertical gap that could split a block of text in two, best first."""

    def __init__(self, settings: ParserSettings, headings: HeadingMatcher):
        self._settings, self._headings = settings, headings

    def candidates(self, segs: List[Segment], narrow: Sequence[float] = ()) -> List[Tuple[int, List[Segment], List[Segment]]]:
        gutter, h, rows_of = self._settings.min_gutter, self._headings, SegmentOps.group_rows
        rows = rows_of(segs)
        found = []
        for x in sorted({round(s.x0 - 0.5, 1) for s in segs}):
            clear = 0.0 if any(abs(x - e) < 1.5 for e in narrow) else gutter
            run, gate = [], None  # gate: the full-width row just above the run
            for row in rows + [None]:
                blocked = row is None or any(s.x0 < x and s.x1 > x - clear for s in row)
                if not blocked:
                    run += row
                    continue
                above, gate = gate, row
                left = [s for s in run if s.x0 < x]
                right = [s for s in run if s.x0 >= x]
                run = []
                # a heading with nothing beside or under it belongs to what follows
                while left and right:
                    last = max(left, key=lambda s: s.y1)
                    if h.heading_of(last.text, last.size, last.bold) and last.y0 > max(s.y1 for s in right):
                        left.remove(last)
                    else:
                        break
                # the short last line of a paragraph above ("ries.") is not a column
                while left and right and above:
                    first = min(left, key=lambda s: s.y0)
                    if (first.y1 <= min(s.y0 for s in right) + 1
                            and any(a.x1 > x and abs(a.x0 - first.x0) < 3 for a in above)):
                        left.remove(first)
                    else:
                        break
                # a heading above text that flows in both columns spans them both
                while left and right:
                    first = min(left, key=lambda s: s.y0)
                    top = min(right, key=lambda s: s.y0)
                    if (h.heading_of(first.text, first.size, first.bold) and first.y1 < top.y0
                            and not h.heading_of(top.text, top.size, top.bold)):
                        left.remove(first)
                    else:
                        break
                if len(rows_of(left)) < 2 or len(rows_of(right)) < 2:
                    continue  # justified text has wide gaps: pieces of one line are not columns
                overlap = (min(max(s.y1 for s in left), max(s.y1 for s in right))
                           - max(min(s.y0 for s in left), min(s.y0 for s in right)))
                if overlap <= 0 or max(s.x1 for s in left) - min(s.x0 for s in left) < 40:
                    continue
                found.append((min(len(rows_of(left)), len(rows_of(right))) * 100 + len(left) + len(right),
                              left, right))
        return sorted(found, key=lambda f: -f[0])


class ReadingOrder:
    def __init__(self, classifier: ColumnClassifier, finder: ColumnCandidateFinder):
        self._classifier, self._finder = classifier, finder

    @staticmethod
    def emit(segs: List[Segment], path: tuple, merge: bool = True) -> List[Line]:
        out: List[Line] = []
        for row in SegmentOps.group_rows(segs):
            texts = [s for s in row if not s.table]
            for s in row:
                out += s.table
            if merge and texts:
                cur = texts[0]
                for s in texts[1:]:
                    cur = SegmentOps.join(cur, s, " " if cur.text.endswith(":") else " | ")
                texts = [cur]
            out += [Line(text=s.text, size=s.size, bold=s.bold, bbox=(s.x0, s.y0, s.x1, s.y1),
                         stream=path, src=s.src) for s in texts]
        return out

    def order(self, segs: List[Segment], path: tuple, narrow: Sequence[float] = ()) -> List[Line]:
        """Return the lines of a region in human reading order."""
        if not segs:
            return []
        for _, left, right in self._finder.candidates(segs, narrow):
            kind = self._classifier.classify(left, right)
            block = left + right
            ids = {id(s) for s in block}
            top = min(s.y0 for s in block)
            rest = [s for s in segs if id(s) not in ids]
            above = [s for s in rest if s.cy < top]
            below = [s for s in rest if s.cy >= top]
            if kind == "columns":
                middle = self.order(left, path + ("L",), narrow) + self.order(right, path + ("R",), narrow)
            elif kind == "labels":
                middle = self.emit(block, path, merge=False)
            else:
                # keep looking: a real column gutter may still exist
                if any(self._classifier.classify(l, r) == "columns"
                       for _, l, r in self._finder.candidates(block)):
                    continue
                middle = self.emit(block, path)
            return self.order(above, path, narrow) + middle + self.order(below, path, narrow)
        return self.emit(segs, path)
