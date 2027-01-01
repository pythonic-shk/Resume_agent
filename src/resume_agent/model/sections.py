"""One Pydantic model per section of a resume.

Every model carries its own ``source_reference``. List-like sections share
``ListSection``; the subclasses exist so each section has its own type and schema.
"""
from typing import ClassVar, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_serializer

from resume_agent.model.source_reference import SourceReference


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # keys left out of the JSON while they are None (they are optional, not "null")
    omit_when_none: ClassVar[Tuple[str, ...]] = ()

    @model_serializer(mode="wrap")
    def _drop_empty_optionals(self, handler):
        data = handler(self)
        for key in self.omit_when_none:
            if data.get(key) is None:
                data.pop(key, None)
        return data


class Referenced(_Strict):
    """Mixin: where in the PDF this part was read from."""

    source_reference: List[SourceReference] = Field(default_factory=list)


# ------------------------------------------------------------------ profile and contact
class TotalExperience(_Strict):
    months: int
    years: float
    text: str
    approximate: bool
    months_if_latest_ongoing: Optional[int] = None
    omit_when_none: ClassVar[Tuple[str, ...]] = ("months_if_latest_ongoing",)


class Profile(Referenced):
    name: Optional[str] = None
    title: Optional[str] = None
    total_experience: Optional[TotalExperience] = None
    details: List[str] = Field(default_factory=list)
    last_updated: Optional[str] = None  # from a page header or footer
    omit_when_none: ClassVar[Tuple[str, ...]] = ("last_updated",)


class Contact(Referenced):
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)
    links: List[str] = Field(default_factory=list)
    address: Optional[str] = None
    other: Optional[List[str]] = None  # personal details: date of birth, nationality...
    omit_when_none: ClassVar[Tuple[str, ...]] = ("address", "other")


# ------------------------------------------------------------------ dated entries
class Entry(Referenced):
    """A job, a degree or a research position."""

    dates: Optional[str] = None
    lines: List[str] = Field(default_factory=list)
    type: Optional[str] = None  # "highlights" for an overview that is not a job
    title: Optional[str] = None
    company: Optional[str] = None
    omit_when_none: ClassVar[Tuple[str, ...]] = ("type", "title", "company")


class WorkExperienceEntry(Entry):
    pass


class EducationEntry(Entry):
    pass


class ResearchEntry(Entry):
    pass


# ------------------------------------------------------------------ list sections
class ListSection(Referenced):
    items: List[str] = Field(default_factory=list)


class SummarySection(ListSection):
    pass


class UnnamedSection(ListSection):
    """Text on the page that no section claimed."""


class LinksSection(ListSection):
    pass


class SkillsSection(ListSection):
    pass


class LanguagesSection(ListSection):
    pass


class InterestsSection(ListSection):
    pass


class LearningSection(ListSection):
    pass


class CertificationSection(ListSection):
    pass


class ProjectsSection(ListSection):
    pass


class AchievementsSection(ListSection):
    pass


class ResponsibilitiesSection(ListSection):
    pass


class ReferenceSection(ListSection):
    pass


class CourseworkSection(ListSection):
    pass


class OtherSection(ListSection):
    """A section whose heading the parser does not know (kept, never dropped)."""
