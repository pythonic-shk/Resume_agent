"""Profile details that belong to another section. The model only labels line numbers."""
from typing import List, Literal

from pydantic import BaseModel

from resume_agent.llm import LlmRequest, LlmResponse
from resume_agent.llm.reply import parse_reply
from resume_agent.model.validation import ProposedBlock
from resume_agent.validator.review.base import Finding, ReviewRejected, ReviewTask, numbered

_SYSTEM = ("You are given the numbered lines a resume parser left in the header of a resume. Header lines are "
           "a location, a tagline or a short summary. List only the lines that belong to another section, "
           "each with that section. Return an empty list if every line is a header line.")


class _Label(BaseModel):
    line: int
    section: Literal["summary", "skills", "education", "work_experience", "projects", "achievements",
                     "certification", "interests", "languages"]


class _Reply(BaseModel):
    misfiled: List[_Label]


class MisfiledLinesTask(ReviewTask):
    name = "misfiled_lines"
    CODES = ("SKILLS_IN_PROFILE", "PROFILE_HOLDS_SECTION_TEXT")

    def find(self, sections):
        profile = sections.get("profile")
        if not profile or not any(i.code in self.CODES for i in profile.issues) or not profile.value.details:
            return []
        return [Finding(section="profile", location="details", lines=list(profile.value.details))]

    def request(self, finding) -> LlmRequest:
        return LlmRequest(system=_SYSTEM, prompt=numbered(finding.lines), reply_schema=_Reply.model_json_schema())

    def verify(self, finding, response: LlmResponse):
        labels = parse_reply(response, _Reply).misfiled
        numbers = [label.line for label in labels]
        if len(numbers) != len(set(numbers)) or not all(1 <= n <= len(finding.lines) for n in numbers):
            raise ReviewRejected("a line number is repeated or was not given")
        grouped = {}
        for label in sorted(labels, key=lambda item: item.line):
            grouped.setdefault(label.section, []).append(finding.lines[label.line - 1])
        return [ProposedBlock(section=section, lines=lines) for section, lines in grouped.items()]
