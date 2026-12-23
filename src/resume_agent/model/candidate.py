
from typing import List, Literal, Optional
from pydantic import Field, RootModel

from resume_agent.model.base import ResumeModel

class SourceReference(ResumeModel):
    document_id: str
    section: Optional[str] = None
    subsection: Optional[str] = None

    # Position within the parsed document
    block_id: str
    paragraph_index: Optional[int] = None
    table_index: Optional[int] = None
    row_index: Optional[int] = None
    column_index: Optional[int] = None
    page_number: Optional[int] = None

    # Original text used as evidence
    original_text: str

class ExtractedField(ResumeModel):
    value: Optional[str] = None
    source_references: list[SourceReference] = Field(default_factory=list)


class WorkExperienceItem(ResumeModel):
    """One position held by the candidate."""

    item_type: Literal[
        "achievement",
        "responsibility",
        "project",
        "other",
    ]

class WorkExperienceInstance(WorkExperienceItem):
    """One attribute of a work experience position."""

    company: Optional[ExtractedField] = None
    job_title: Optional[ExtractedField] = None
    location: Optional[ExtractedField] = None

    # Preserve the original date wording during initial extraction.
    start_date_text: Optional[ExtractedField] = None
    end_date_text: Optional[ExtractedField] = None
    is_current: bool = False


class WorkExperienceList(RootModel[List[WorkExperienceInstance]]):
    """A list of work experiences."""
    root: List[WorkExperienceInstance] = Field(default_factory=list)

    def append(self, item: WorkExperienceInstance) -> None:
        self.root.append(item)

class WorkExperience(ResumeModel):
    company: Optional[ExtractedField] = None
    job_title: Optional[ExtractedField] = None
    location: Optional[ExtractedField] = None
    start_date_text: Optional[ExtractedField] = None
    end_date_text: Optional[ExtractedField] = None
    is_current: bool = False
    experience_in_months: Optional[int] = None
    items: List[WorkExperienceItem] = Field(default_factory=list)



class Education(ResumeModel):
    """One educational qualification."""

    institution: Optional[ExtractedField] = None
    degree: Optional[ExtractedField] = None
    field_of_study: Optional[ExtractedField] = None
    start_date: Optional[ExtractedField] = None
    end_date: Optional[ExtractedField] = None
    grade: Optional[ExtractedField] = None

class EducationList(RootModel[List[Education]]):
    """A list of educational qualifications."""
    pass


class Certification(ResumeModel):
    """One professional certification."""

    name: Optional[ExtractedField] = None
    issuer: Optional[ExtractedField] = None
    date_text: Optional[ExtractedField] = None

    sources: List[SourceReference] = Field(default_factory=list)


class ProfessionalLink(ResumeModel):
    platform: Optional[ExtractedField]  # linkedin, github, portfolio, etc.
    url: Optional[ExtractedField] 
    description: Optional[ExtractedField] = None

class ProfessionalLinkList(RootModel[List[ProfessionalLink]]):
    """A list of professional links."""
    pass


class ContactInfo(ResumeModel):
    email: Optional[ExtractedField] = None
    phone: Optional[ExtractedField] = None
    location: Optional[ExtractedField] = None
    links: list[ProfessionalLink] = Field(default_factory=list)


class Profile(ResumeModel):
    full_name: Optional[ExtractedField] = None
    role: Optional[ExtractedField] = None
    original_summary: Optional[ExtractedField] = None

class Skills(ResumeModel):
    skills: list[str] = Field(default_factory=list)

class CandidateProfile(Profile, Skills, Certification, ContactInfo):
    """A comprehensive candidate profile containing all extracted information."""
    work_experience: WorkExperienceList = Field(default_factory=lambda: WorkExperienceList([]))
    education: EducationList = Field(default_factory=lambda: EducationList([]))


class ExperienceGroups(ResumeModel):
    groups: List[List[int]]                 # one list of block numbers per job
    method: str                             # "regex" | "llm" | "none"
    notes: List[str] = Field(default_factory=list)