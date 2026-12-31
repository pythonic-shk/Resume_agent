"""Splitting a section into dated records: one job, one degree, one research position each."""
import re
from typing import List, Type

from resume_agent.model.sections import Entry
from resume_agent.parser.config import Vocabulary
from resume_agent.parser.dates import DateParser
from resume_agent.parser.references import ReferenceFactory
from resume_agent.parser.text import Text


_YEAR_ROW = re.compile(r"^(?P<years>(?:19|20)\d\d(?:\s*[-–—\u00ad\u2010]\s*(?:(?:19|20)\d\d|\d\d))?)\s*\|")

class EntryBuilder:
    def __init__(self, dates: DateParser, vocab: Vocabulary):
        self._dates, self._vocab = dates, vocab

    # ------------------------------------------------------------------ public
    def build(self, lines: list, entry_cls: Type[Entry]) -> List[Entry]:
        """Education / research: one record per date range or year."""
        if entry_cls.__name__.startswith("Education"):  # "2019 | Class 12th" per line: one entry each
            rows = self._year_rows([t for t in lines if t != self._vocab.NEW_BLOCK])
            if rows:
                return [self._model(entry_cls, d) for d in rows]
        return [self._model(entry_cls, d) for d in self._entries(lines)]

    def build_work(self, content: list, entry_cls: Type[Entry]) -> List[Entry]:
        """Jobs from all work headings. A block with no date range that comes before the dated jobs
        is an overview ("highlights"), not a job."""
        blocks = [[]]
        for line in content:
            if line == self._vocab.NEW_BLOCK:
                blocks.append([])
            else:
                blocks[-1].append(line)
        dated = [i for i, b in enumerate(blocks) if any(self._dates.job_date(t) for t in b)]
        if not dated:
            return [self._model(entry_cls, d) for d in self._entries([t for b in blocks for t in b])]
        result = []
        overview = [t for b in blocks[:dated[0]] for t in b]
        if overview:
            result.append({"type": "highlights", "dates": None, "lines": overview})
        jobs = []
        for i, b in enumerate(blocks[dated[0]:], dated[0]):
            if i in dated:
                jobs += self._entries(b)
            else:  # e.g. a repeated heading on the next page
                jobs[-1]["lines"] += b
        return [self._model(entry_cls, d) for d in result + jobs]

    # ------------------------------------------------------------------ internals
    @staticmethod
    def _model(entry_cls: Type[Entry], draft: dict) -> Entry:
        refs = ReferenceFactory.of_texts(draft["lines"])
        if entry_cls.__name__.startswith("Education"):  # a school row stays whole, under "lines"
            draft = {k: v for k, v in draft.items() if k not in ("title", "company")}
        return entry_cls(dates=draft.get("dates"), lines=[str(t) for t in draft["lines"]],
                         type=draft.get("type"), title=draft.get("title"), company=draft.get("company"),
                         source_reference=ReferenceFactory.build(refs))

    @staticmethod
    def _year_rows(lines: list) -> List[dict]:
        """Entries of a list whose first line, and at least one more, open with their own year."""
        led = [(i, m) for i, m in ((i, _YEAR_ROW.match(t)) for i, t in enumerate(lines)) if m]
        if len(led) < 2 or led[0][0] != 0:
            return []
        ends = [i for i, _ in led[1:]] + [len(lines)]
        return [{"dates": m["years"], "lines": lines[i:end]} for (i, m), end in zip(led, ends)]

    def _join_wrapped_dates(self, lines: list) -> list:
        """"September 2018 – June" / "2020" -> one line, keeping where both came from."""
        out = []
        for t in lines:
            if (out and re.search(rf"{self._vocab.month}\.?$", out[-1], re.I)
                    and re.match(r"(?:19|20)\d\d\b", t)):
                prior = out.pop()
                t = Text(prior + " " + t, getattr(prior, "refs", []) + getattr(t, "refs", []))
            out.append(t)
        return out

    def _continues_bullet(self, lines: list, index: int) -> bool:
        """The wrapped rest of a bullet is indented past the bullet; a new title is not."""
        above_text = lines[index - 1] if index else ""
        if not (self._vocab.bullet.match(above_text[:1]) and len(above_text) >= 80):  # short: nothing wrapped
            return False
        above, this = getattr(lines[index - 1], "refs", None), getattr(lines[index], "refs", None)
        return bool(above and this) and min(r[3] for r in this) > min(r[3] for r in above) + 3  # x0

    def _entries(self, lines: list) -> List[dict]:
        v, job_date = self._vocab, self._dates.job_date
        lines = self._join_wrapped_dates(lines)
        anchors = [i for i, t in enumerate(lines) if job_date(t)]
        if not anchors:
            anchors = [i for i, t in enumerate(lines) if re.search(r"\b(19|20)\d{2}\b", t)]
        if not anchors:
            return [{"lines": lines}] if lines else []
        date_first = anchors[0] == 0 and bool(v.leading_date.match(lines[0]))
        starts = []
        for n, i in enumerate(anchors):
            floor = anchors[n - 1] + 1 if n else 0
            j = i
            if date_first and v.leading_date.match(lines[i]):
                starts.append(i)
                continue
            # pull in up to 2 short non-bullet lines above (title / company)
            while j > floor and i - j < 2 and len(lines[j - 1].split()) <= 14 \
                    and not v.bullet.match(lines[j - 1][:1]) and not lines[j - 1].endswith(".") \
                    and not re.search(r"\b(c?gpa|grade|percentage)\b|%", lines[j - 1], re.I) \
                    and not (j >= 2 and lines[j - 2].endswith((",", "-"))) \
                    and not self._continues_bullet(lines, j - 1):  # wrapped text
                j -= 1
            starts.append(j)
        result = []
        if starts[0] and all(v.bullet.match(t[:1]) for t in lines[:starts[0]]):
            result.append({"type": "highlights", "dates": None, "lines": lines[:starts[0]]})
        else:
            starts[0] = 0
        for a, b, i in zip(starts, starts[1:] + [len(lines)], anchors):
            m = job_date(lines[i])
            found = (m.groupdict().get("only") or m.group(0)) if m else None
            record = {"dates": found, "lines": lines[a:b]}
            parts = lines[i].split(" | ")
            if v.leading_date.match(lines[i]) and len(parts) == 3:
                record["title"], record["company"] = parts[1], parts[2]
            result.append(record)
        return result
