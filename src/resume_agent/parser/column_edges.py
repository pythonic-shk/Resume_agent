"""Two layouts where the gap between words says nothing about where a column starts."""
import re
from typing import List

from resume_agent.model.layout import Segment
from resume_agent.parser.segments import SegmentOps


_GRADE = re.compile(r"^(?:c?gpa\s*[:\-]?\s*)?\d{1,2}(?:\.\d+)?\s*(?:%|/\s*10)?$", re.I)

_BRACKETED_GRADE = re.compile(r"^\(\s*c?gpa\s*[:\-]?\s*\d{1,2}(?:\.\d+)?\s*(?:/\s*10)?\s*\)$", re.I)

class NarrowGutterFinder:
    """An x position where many words start and (almost) no word crosses it is a column edge, even
    when the gap to the left column is no wider than a space."""

    MIN_STARTS, MAX_CROSSING, MIN_SHARE = 15, 1, 0.2

    def __init__(self, min_gutter: float):
        self._min_gutter = min_gutter

    def edges(self, words: List[Segment], page_width: float) -> List[float]:
        found = []
        for x in sorted({round(w.x0) for w in words if 0.25 * page_width < w.x0 < 0.75 * page_width}):
            if sum(abs(w.x0 - x) < 1 for w in words) < self.MIN_STARTS:
                continue
            crossing = sum(w.x0 < x - 1.5 and w.x1 > x + 1 for w in words)
            left = sum(w.x1 <= x for w in words)
            if (crossing <= self.MAX_CROSSING and left >= self.MIN_SHARE * len(words)
                    and self._is_tight(words, x)):  # wider gaps are found the ordinary way
                found.append(x)
        return found

    def _is_tight(self, words: List[Segment], x: float) -> bool:
        """Some line has less than a gutter before this column. After "," or ":" the words are one
        phrase, not two columns."""
        for row in SegmentOps.group_rows(words):
            left = [w for w in row if w.x1 <= x]
            if left and any(abs(w.x0 - x) < 1 for w in row):
                last = max(left, key=lambda w: w.x1)
                if 0 < x - last.x1 < self._min_gutter and not last.text.endswith((",", ":")):
                    return True
        return False


class MarginLabelMerger:
    """Dates and labels in a narrow left margin belong to the text beside them, not to a column
    of their own: "Sep 2019 - May 2020 | Paraphrase Generation ..."."""

    MAX_BODY, MIN_LABELS, MAX_WORDS, MIN_DATED = 0.25, 4, 6, 2

    def apply(self, segs: List[Segment], page_width: float) -> List[Segment]:
        # "(GPA: 8.2/10)" at the right edge belongs to its row on any page
        return self._apply_margin(self._join_grades(segs, page_width, _BRACKETED_GRADE), page_width)

    def _apply_margin(self, segs: List[Segment], page_width: float) -> List[Segment]:
        self.single_from = None  # y below which the last page read is one column
        body = self._body_edge(segs, page_width)
        if body is None:
            return segs
        labels = [s for s in segs if s.x1 <= body - 3 and not s.table]
        dated = sum(bool(re.search(r"(?:19|20)\d\d", s.text)) for s in labels)  # not a rail of headings
        if (len(labels) < self.MIN_LABELS or dated < self.MIN_DATED
                or any(s.text.rstrip().endswith(":") for s in labels)  # "Status:", read as rows already
                or any(len(s.text.split()) > self.MAX_WORDS for s in labels)):
            return segs
        self.single_from = min(s.y0 for s in segs if abs(s.x0 - body) < 2) - 2  # under the header block
        labels = self._join_brackets(labels)
        rest = [s for s in segs if not (s.x1 <= body - 3 and not s.table)]
        for label in labels:
            beside = [s for s in rest if abs(s.x0 - body) < 25 and abs(s.cy - label.cy) < 0.6 * label.size]
            if beside:
                target = min(beside, key=lambda s: s.x0)
                rest[rest.index(target)] = SegmentOps.join(label, target, " | ")
            else:
                rest.append(label)
        return self._join_grades(rest, page_width, _GRADE)

    @staticmethod
    def _join_grades(segs: List[Segment], page_width: float, grade_pattern) -> List[Segment]:
        """On such a page a "97.30 %" at the right edge belongs to its row too."""
        out = list(segs)
        for grade in [s for s in segs if s.x0 > 0.75 * page_width and grade_pattern.match(s.text)]:
            beside = [s for s in out if s is not grade and s.x1 <= grade.x0 and abs(s.cy - grade.cy) < 0.6 * grade.size]
            if beside:
                target = max(beside, key=lambda s: s.x1)
                out[out.index(target)] = SegmentOps.join(target, grade, " | ")
                out.remove(grade)
        return out

    def _body_edge(self, segs: List[Segment], page_width: float):
        """The leftmost x near the margin that many lines start at and no short label crosses."""
        for x in sorted({round(s.x0) for s in segs if s.x0 < self.MAX_BODY * page_width}):
            aligned = sum(abs(s.x0 - x) < 2 for s in segs)
            left = [s for s in segs if s.x1 <= x - 3]
            crossing = sum(s.x0 < x - 3 and s.x1 > x + 3 for s in segs)
            if aligned >= 8 and len(left) >= self.MIN_LABELS and crossing <= 2:
                return x
        return None

    @staticmethod
    def _join_brackets(labels: List[Segment]) -> List[Segment]:
        """"[Publication" above "and Poster]" is one label."""
        out: List[Segment] = []
        for s in sorted(labels, key=lambda s: s.y0):
            if out and out[-1].text.startswith("[") and "]" not in out[-1].text \
                    and s.y0 - out[-1].y0 < 2 * s.size:
                first = out[-1]
                first.text, first.src = f"{first.text} {s.text}", first.src + s.src
            else:
                out.append(s)
        return out
