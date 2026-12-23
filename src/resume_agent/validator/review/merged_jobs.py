"""Two jobs parsed as one: the entry holds more than one date range."""
from typing import List, Optional

from pydantic import BaseModel

from resume_agent.llm import LlmRequest, LlmResponse
from resume_agent.llm.reply import parse_reply
from resume_agent.model.validation import ProposedBlock
from resume_agent.validator.dates import PeriodReader
from resume_agent.validator.review.base import Finding, ReviewRejected, ReviewTask, numbered

_SYSTEM = ("You are given the numbered lines of one work experience entry of a resume. It may really be "
           "several jobs. A job has its own employer or title and its own date range, and its title and "
           "employer lines belong to it. Dates mentioned inside a description do not start a new job. "
           "Return each job as its first and last line number, in order, covering every line once. "
           "If it is one job, return one range covering all lines.")


class _Range(BaseModel):
    first: int
    last: int


class _Reply(BaseModel):
    jobs: List[_Range]


class MergedJobsTask(ReviewTask):
    name = "merged_jobs"
    SECTION = "work_experience"

    def __init__(self, reader: Optional[PeriodReader] = None):
        self._reader = reader or PeriodReader()

    def find(self, sections):
        section = sections.get(self.SECTION)
        findings = []
        for i, entry in enumerate(section.value if section else []):
            dated = [n for n, line in enumerate(entry.lines, 1) if self._date(line)]
            if entry.type != "highlights" and len(dated) > 1:
                findings.append(Finding(section=self.SECTION, location=f"entry {i}", lines=entry.lines,
                                        candidates=dated))
        return findings

    def request(self, finding) -> LlmRequest:
        return LlmRequest(system=_SYSTEM, prompt=numbered(finding.lines), reply_schema=_Reply.model_json_schema())

    def verify(self, finding, response: LlmResponse):
        jobs = parse_reply(response, _Reply).jobs
        expected = 1
        for job in jobs:
            if job.first != expected or job.last < job.first:
                raise ReviewRejected("the ranges skip, repeat or reorder lines")
            expected = job.last + 1
        if expected != len(finding.lines) + 1:
            raise ReviewRejected("the ranges do not cover exactly the lines given")
        if len(jobs) == 1:
            return []
        blocks = []
        for job in jobs:
            lines = finding.lines[job.first - 1:job.last]
            dates = [found for found in (self._date(line) for line in lines) if found]
            if len(dates) != 1:
                raise ReviewRejected(f"lines {job.first}-{job.last} hold {len(dates)} date ranges, not one")
            blocks.append(ProposedBlock(section=self.SECTION, lines=lines, dates=dates[0]))
        return blocks

    def _date(self, line: str) -> Optional[str]:
        return self._reader.find_range(line)
