"""A section heading read as content, so that the section after it was swallowed."""
from typing import List, Literal, Optional

from pydantic import BaseModel

from resume_agent.llm import LlmRequest, LlmResponse
from resume_agent.llm.reply import parse_reply
from resume_agent.model.validation import ProposedBlock
from resume_agent.validator.review.base import Finding, ReviewRejected, ReviewTask, numbered
from resume_agent.validator.review.headings import HeadingCatalog

_SECTIONS = Literal["none", "work_experience", "education", "skills", "projects", "summary",
                    "certification", "achievements"]
_SYSTEM = ("You are given the numbered lines of one section of a resume. A heading of another section may "
           "have been read as an ordinary line. If a new section starts, return the line number of its "
           "heading and which section it is. A sub-label inside the current section is not a new section: "
           "then return starts_at 0 and section none.")


class _Reply(BaseModel):
    starts_at: int
    section: _SECTIONS


class MisplacedHeadingTask(ReviewTask):
    name = "misplaced_heading"
    MAX_LINES = 120  # keeps the prompt small enough for a small model

    def __init__(self, catalog: Optional[HeadingCatalog] = None):
        self._catalog = catalog or HeadingCatalog()

    def find(self, sections):
        findings = []
        for name, section in sections.items():
            lines = self._lines(section.value)
            hits = [n for n, line in enumerate(lines, 1)
                    if (other := self._catalog.section_of(line)) and other != name and other not in sections]
            if hits:
                findings.append(Finding(section=name, location=f"line {hits[0]}", lines=lines, candidates=hits,
                                        blocks=self._blocks(name, section.value)))
        return findings

    @staticmethod
    def _lines(value) -> List[str]:
        if isinstance(value, list):
            return [line for entry in value for line in entry.lines]
        return list(getattr(value, "items", []) or [])

    def _blocks(self, name, value) -> List[ProposedBlock]:
        if isinstance(value, list):
            return [ProposedBlock(section=name, lines=e.lines, dates=e.dates) for e in value]
        return [ProposedBlock(section=name, lines=self._lines(value))]

    @staticmethod
    def _keep(blocks: List[ProposedBlock], count: int) -> List[ProposedBlock]:
        """The first ``count`` lines, still grouped as they were."""
        kept = []
        for block in blocks:
            if count <= 0:
                break
            lines = block.lines[:count]
            count -= len(lines)
            whole = len(lines) == len(block.lines)
            dates = block.dates if whole or any((block.dates or "\0") in line for line in lines) else None
            kept.append(ProposedBlock(section=block.section, lines=lines, dates=dates))
        return kept

    def request(self, finding) -> LlmRequest:
        if len(finding.lines) > self.MAX_LINES:
            raise ReviewRejected(f"the section has more than {self.MAX_LINES} lines")
        flagged = ", ".join(map(str, finding.candidates))
        return LlmRequest(system=_SYSTEM, reply_schema=_Reply.model_json_schema(),
                          prompt=f"Current section: {finding.section}\nLines to check: {flagged}\n"
                                 f"{numbered(finding.lines)}")

    def verify(self, finding, response: LlmResponse):
        reply = parse_reply(response, _Reply)
        if reply.starts_at == 0 and reply.section == "none":
            return []
        if reply.starts_at not in finding.candidates:
            raise ReviewRejected(f"line {reply.starts_at} is not one of the flagged lines")
        if reply.section in ("none", finding.section):
            raise ReviewRejected(f"not a different section: {reply.section}")
        before, after = finding.lines[:reply.starts_at - 1], finding.lines[reply.starts_at:]
        if not after:
            raise ReviewRejected("nothing follows the heading")
        return self._keep(finding.blocks, len(before)) + [ProposedBlock(section=reply.section, lines=after)]
