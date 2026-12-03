
from typing import List, Literal, Optional
from pydantic import Field

from resume_agent.models.base import ResumeModel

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

    original_text: Optional[str] = None
    item_type: Literal[
        "achievement",
        "responsibility",
        "project",
        "other",
    ]

class WorkExperienceInstance(ResumeModel):
    """One attribute of a work experience position."""

    company: Optional[ExtractedField]
    job_title: Optional[ExtractedField] = None
    location: Optional[ExtractedField] = None

    # Preserve the original date wording during initial extraction.
    start_date_text: Optional[ExtractedField] = None
    end_date_text: Optional[ExtractedField] = None
    is_current: Optional[ExtractedField] = None
    original_text: Optional[str] = None
    item_type: Literal[
        "achievement",
        "responsibility",
        "project",
        "other",
    ]


class WorkExperienceList(ResumeModel):
    """A list of work experiences."""

    work_experience: List[WorkExperienceInstance] = Field(default_factory=list)

class WorkExperience(ResumeModel):
    """One employment position held by the candidate."""

    company: Optional[ExtractedField]
    job_title: Optional[ExtractedField] = None
    location: Optional[ExtractedField] = None

    # Preserve the original date wording during initial extraction.
    start_date_text: Optional[ExtractedField] = None
    end_date_text: Optional[ExtractedField] = None
    is_current: Optional[ExtractedField] = None
    experience_in_months: Optional[int] = None

    # List of achievements, responsibilities, projects, and other relevant experience statements.
    items: List[WorkExperienceItem] = Field(default_factory=list)



class Education(ResumeModel):
    """One educational qualification."""

    institution: Optional[ExtractedField] = None
    degree: Optional[ExtractedField]
    field_of_study: Optional[ExtractedField] = None
    start_date: Optional[ExtractedField] = None
    end_date: Optional[ExtractedField] = None
    grade: Optional[ExtractedField] = None


class Certification(ResumeModel):
    """One professional certification."""

    name: Optional[ExtractedField]
    issuer: Optional[ExtractedField] = None
    date_text: Optional[ExtractedField] = None

    sources: List[SourceReference] = Field(default_factory=list)


class ProfessionalLink(ResumeModel):
    platform: Optional[ExtractedField]  # linkedin, github, portfolio, etc.
    url: Optional[ExtractedField] 
    description: Optional[ExtractedField] = None


class ContactInfo(ResumeModel):
    email: Optional[ExtractedField] = None
    phone: Optional[ExtractedField] = None
    location: Optional[ExtractedField] = None
    links: list[ProfessionalLink] = Field(default_factory=list)


class CandidateProfile(ResumeModel):
    full_name: Optional[ExtractedField] = None
    contact: ContactInfo = Field(default_factory=ContactInfo)
    role: Optional[ExtractedField] = None
    original_summary: Optional[ExtractedField] = None
    skills: list[ExtractedField] = Field(default_factory=list)
    work_experience: list["WorkExperience"] = Field(
        default_factory=list
    )
    education: list["Education"] = Field(default_factory=list)
    certifications: list["Certification"] = Field(
        default_factory=list
    )
