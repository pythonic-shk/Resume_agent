
from typing import Literal

from pydantic import Field, HttpUrl

from resume_agent.models.base import ResumeModel


class JobModel(ResumeModel):
    """Base model for job description data."""


class JobSource(JobModel):
    source_type: Literal["pasted_text", "url", "file"]
    source_name: str | None = None
    source_url: HttpUrl | None = None


class RequirementEvidence(JobModel):
    """Where a requirement was found in the source description."""

    block_id: str
    original_text: str
    section: str | None = None
    paragraph_index: int | None = None


class JobRequirement(JobModel):
    """One atomic requirement extracted from a job description."""

    requirement_id: str

    category: Literal[
        "technical_skill",
        "responsibility",
        "experience",
        "education",
        "certification",
        "domain_knowledge",
        "soft_skill",
        "other",
    ]

    description: str
    requirement_type: Literal["required", "preferred", "unspecified"] = (
        "unspecified"
    )

    # Keep priority distinct from whether the requirement is mandatory.
    priority: Literal["high", "medium", "low"] = "medium"

    # Examples: Python, RAG, Kubernetes.
    related_skills: list[str] = Field(default_factory=list)

    # Examples: "5+ years", "experience leading projects".
    experience_constraint: str | None = None

    evidence: list[RequirementEvidence] = Field(
        default_factory=list
    )


class JobDescription(JobModel):
    """The source job description and its structured interpretation."""

    job_id: str
    title: str | None = None
    company: str | None = None
    location: str | None = None
    employment_type: str | None = None

    source: JobSource
    original_text: str

    requirements: list[JobRequirement] = Field(
        default_factory=list
    )
