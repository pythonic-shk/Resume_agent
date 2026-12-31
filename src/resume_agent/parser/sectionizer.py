"""Walking the lines in reading order and sorting them under the heading they belong to."""
from typing import Dict, List, Optional, Tuple

from resume_agent.model.layout import Line
from resume_agent.parser.config import Vocabulary
from resume_agent.parser.dates import DateParser
from resume_agent.parser.headings import HeadingMatcher
from resume_agent.parser.references import ReferenceFactory
from resume_agent.parser.section_content import SectionContent
from resume_agent.parser.text import Text, compact


class HeadingStatistics:
    """What this resume's headings look like: how big, how styled, how decorated."""

    ENTRY_SECTIONS = ("work_experience", "education", "projects", "responsibilities", "reference", "research")

    def __init__(self, lines: List[Line], headings: HeadingMatcher):
        sizes = sorted(l.size for l in lines for _ in l.text.split())
        self.body = sizes[len(sizes) // 2] if sizes else 10
        body = self.body
        known = [l for l in lines if headings.heading_of(l.text, l.size, l.bold, body)]
        # the size most section headings use; clearly smaller ones are sub-headings
        self._head_sizes = [round(l.size) for l in known]
        self._main_size = (max(set(self._head_sizes), key=self._head_sizes.count)
                           if self._head_sizes else 0)
        self.heading_styles = {self.style(l) for l in known if not self.is_sub(l)
                               and (l.bold or l.size > body * 1.08 or l.text.isupper())}
        self.heading_x = [l.bbox[0] for l in known]
        # do this resume's headings stand out at all, and how are they decorated?
        self.styled_headings = sum(not self.plain(l) for l in known) >= 2
        decorations = [l.decor for l in known if l.decor]
        self.usual_decor = (max(set(decorations), key=decorations.count)
                            if len(decorations) >= 2 and len(decorations) >= 0.6 * len(known) else "")

    @staticmethod
    def style(line: Line) -> tuple:
        return (round(line.size), line.bold, line.text.isupper())

    def is_sub(self, line: Line) -> bool:
        return self._head_sizes.count(self._main_size) >= 3 and line.size < 0.85 * self._main_size

    def plain(self, line: Line) -> bool:
        return not (line.bold or line.size > self.body * 1.08 or line.text.isupper())


class UnknownHeadingDetector:
    """A line styled like the known headings, but matching none of them."""

    def __init__(self, vocab: Vocabulary, headings: HeadingMatcher, dates: DateParser):
        self._vocab, self._headings, self._dates = vocab, headings, dates

    def is_unknown(self, stats: HeadingStatistics, lines: List[Line], i: int, section: str) -> bool:
        ln = lines[i]
        if (section == "profile" or stats.style(ln) not in stats.heading_styles
                or not self._headings.could_be_heading(ln.text, 6) or self._vocab.title_words.search(ln.text)):
            return False
        big = ln.size > stats.body * 1.1
        if not big:  # body-size headings: be much stricter
            if (self._vocab.degree.search(ln.text)
                    or not any(abs(ln.bbox[0] - x) < 6 for x in stats.heading_x)):
                return False
            entry = section in stats.ENTRY_SECTIONS
            # a company or job title has its date just below it
            decorated = bool(stats.usual_decor) and ln.decor == stats.usual_decor
            if entry and (not (ln.text.isupper() or decorated)
                          or any(self._dates.job_date(n.text) for n in lines[i + 1:i + 3])):
                return False
        return True


class Sectionizer:
    def __init__(self, vocab: Vocabulary, headings: HeadingMatcher, dates: DateParser):
        self._vocab, self._headings, self._dates = vocab, headings, dates
        self._unknown = UnknownHeadingDetector(vocab, headings, dates)

    def split(self, lines: List[Line]) -> SectionContent:
        return _Run(self._vocab, self._headings, self._dates, self._unknown, lines).execute()


class _Run:
    """One pass over the lines of one resume (holds the state that changes while reading)."""

    def __init__(self, vocab, headings, dates, unknown, lines):
        self.v, self.h, self.d, self.unknown, self.lines = vocab, headings, dates, unknown, lines
        self.stats = HeadingStatistics(lines, headings)
        self.content = SectionContent()
        self.current: Dict[tuple, str] = {(): "profile"}  # section currently open in each stream
        self.page, self.last = 0, "profile"
        self.inline: Optional[Tuple[str, Line]] = None  # (section, label line) of a "Label: value" row

    # ------------------------------------------------------------------ main loop
    def execute(self) -> SectionContent:
        for i, ln in enumerate(self.lines):
            if self._continue_inline_label(ln) or self._start_inline_label(ln):
                continue
            path = self._stream_section(ln)
            head = self._heading_for(i, ln, path)
            self._promote_headerless_job(ln, path, head)
            self._file_line(i, ln, path, head)
            self.last = self.current[path]
        return self.content

    # ------------------------------------------------------------------ "Tech: Meteor, ..." rows
    def _continue_inline_label(self, ln: Line) -> bool:
        if not self.inline:
            return False
        section_name, start = self.inline
        if (ln.page == start.page and ln.bbox[0] > start.bbox[0] + 30
                and 0 <= ln.bbox[1] - start.bbox[3] < ln.size):
            prior = self.content.lines[section_name][-1]
            self.content.lines[section_name][-1] = Text(prior + " " + ln.text,
                                                        prior.refs + ReferenceFactory.of_line(ln))
            return True
        self.inline = None
        return False

    def _start_inline_label(self, ln: Line) -> bool:
        label, colon, value = ln.text.partition(":")
        if (self.current.get(ln.stream, self.last) in ("profile", "summary") and value.strip()
                and len(label.split()) <= 3 and compact(label) in self.v.aliases):
            name = self.v.aliases[compact(label)]
            self.content.lines.setdefault(name, []).append(Text(value.strip(), ReferenceFactory.of_line(ln)))
            self.inline = name, ln
            return True
        return False

    # ------------------------------------------------------------------ which section is open
    def _stream_section(self, ln: Line) -> tuple:
        if ln.page != self.page:  # carry the open section over a page break
            self.page, self.current = ln.page, {(): self.last}
        path = ln.stream
        if path not in self.current:  # a new column inherits from its parent only
            parent = next(path[:i] for i in range(len(path) - 1, -1, -1) if path[:i] in self.current)
            self.current[path] = self.current[parent]
        return path

    # ------------------------------------------------------------------ is this line a heading?
    def _heading_for(self, i: int, ln: Line, path: tuple):
        stats, section = self.stats, self.current[path]
        head = self.h.heading_of(ln.text, ln.size, ln.bold, stats.body)
        if head and section == "skills" and ":" in ln.text and not ln.text.isupper():
            head = None  # "Languages:" / "Tools:" are sub-labels
        if (head and head[1] and section in ("education", "work_experience")
                and not ln.bold and ln.size <= stats.body * 1.08 and not ln.spaced):
            head = None
        # a word such as "Tools" in plain running text is not a heading
        if (head and not head[1] and stats.styled_headings and stats.plain(ln)
                and not (ln.rail or ln.decor or ln.spaced)):
            head = None
        set_apart = (ln.decor or ln.spaced) and (ln.bold or ln.text.isupper())
        if not head and (ln.rail or set_apart or stats.style(ln) in stats.heading_styles
                         or ln.size > stats.body * 1.15):
            guess = (None if (i > 0 and self.d.job_date(self.lines[i - 1].text))
                     else self.h.loose_heading(ln.text))
            if guess and (section != "profile" or ln.size > stats.body * 1.15 or ln.rail):
                head = (guess, "")
        if ln.rail and not head:  # position proves it is a heading
            head = ("other: " + ln.text, "")
        # "GRADUATE" / "UNDERGRADUATE" under Coursework or Skills stay inside it
        if head and not head[1] and section in ("coursework", "skills") and stats.is_sub(ln):
            head = None
        return head

    # ------------------------------------------------------------------ jobs with no heading
    def _promote_headerless_job(self, ln: Line, path: tuple, head) -> None:
        section = self.current[path]
        if not (not head and self.d.date_range(ln.text)
                and (section in self.v.NO_DATES_EXPECTED
                     or (section.startswith("other: ") and self.v.title_words.search(section[7:])))):
            return
        previous = self.content.open(section)
        header = []
        while previous and len(header) < 2 and self._is_header_line(previous[-1]):
            header.insert(0, previous.pop())
        if section.startswith("other: ") and not previous:
            header.insert(0, Text(section[7:], self.content.headings.pop(section, [])))  # a job title
            del self.content.lines[section]
        new = "education" if self.v.degree.search(" ".join(header + [ln.text])) else "work_experience"
        self.current[path] = self.current[()] = new
        self.content.open(new).extend(header)

    def _is_header_line(self, text: str) -> bool:
        """Could be the title or company line sitting above a date range."""
        return (len(text.split()) <= 10 and not text.endswith((".", ",")) and ":" not in text
                and not self.v.bullet.match(text[:1]))

    # ------------------------------------------------------------------ put the line somewhere
    def _file_line(self, i: int, ln: Line, path: tuple, head) -> None:
        content, refs = self.content, ReferenceFactory.of_line(ln)
        if head:
            for old in [k for k in self.current if len(k) > len(path) and k[:len(path)] == path]:
                del self.current[old]
            self.current[path], text = head
            content.add_heading_refs(head[0], refs)
            found = content.open(head[0])
            if head[0] == "work_experience" and found:
                found.append(self.v.NEW_BLOCK)  # a second work heading
            if text:
                content.lines[head[0]].append(Text(text, refs))
        elif self.unknown.is_unknown(self.stats, self.lines, i, self.current[path]):
            self.current[path] = "other: " + ln.text  # unrecognised heading
            content.add_heading_refs(self.current[path], refs)
            content.open(self.current[path])
        else:
            content.open(self.current[path]).append(Text(ln.text, refs))
