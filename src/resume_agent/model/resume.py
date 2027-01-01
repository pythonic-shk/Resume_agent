"""The whole resume, and the raw object that holds the parser's JSON for schema evaluation."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_serializer

from resume_agent.model.sections import (AchievementsSection, CertificationSection, Contact, CourseworkSection,
                       EducationEntry, InterestsSection, LanguagesSection, LearningSection,
                       LinksSection, OtherSection, ProjectsSection, Profile, ReferenceSection,
                       ResearchEntry, ResponsibilitiesSection, SkillsSection, SummarySection, UnnamedSection,
                       WorkExperienceEntry)

OTHER_PREFIX = "other: "


class Resume(BaseModel):
    """The validated result. Sections that are not in the PDF stay ``None`` and are left
    out of the JSON, exactly as before."""

    model_config = ConfigDict(extra="forbid")

    profile: Profile
    contact: Contact
    summary: Optional[SummarySection] = None
    links: Optional[LinksSection] = None
    skills: Optional[SkillsSection] = None
    languages: Optional[LanguagesSection] = None
    interests: Optional[InterestsSection] = None
    learning: Optional[LearningSection] = None
    work_experience: Optional[List[WorkExperienceEntry]] = None
    education: Optional[List[EducationEntry]] = None
    research: Optional[List[ResearchEntry]] = None
    certification: Optional[CertificationSection] = None
    projects: Optional[ProjectsSection] = None
    achievements: Optional[AchievementsSection] = None
    responsibilities: Optional[ResponsibilitiesSection] = None
    reference: Optional[ReferenceSection] = None
    coursework: Optional[CourseworkSection] = None
    unnamed: Optional[UnnamedSection] = None
    others: Dict[str, OtherSection] = Field(default_factory=dict, description="heading -> section")
    warnings: List[str] = Field(default_factory=list)

    @model_serializer(mode="wrap")
    def _flatten(self, handler):
        data = handler(self)
        others = data.pop("others", {})
        for key in [k for k, v in data.items() if v is None]:
            data.pop(key)
        for heading, section in others.items():
            data[OTHER_PREFIX + heading] = section
        return data


def _load(data: Dict[str, Any]) -> Dict[str, Any]:
    """Undo the flattening: ``"other: Volunteering"`` keys go back into ``others``."""
    data = dict(data)
    data["others"] = {k[len(OTHER_PREFIX):]: data.pop(k)
                      for k in [k for k in data if k.startswith(OTHER_PREFIX)]}
    return data


class SchemaIssue(BaseModel):
    location: str
    message: str
    kind: str


class SchemaEvaluation(BaseModel):
    valid: bool
    issues: List[SchemaIssue] = Field(default_factory=list)


class RawResume(BaseModel):
    """What the parser returns: the JSON as parsed, kept raw, plus its schema evaluation.

    ``data`` is the output of the parser exactly as it is stored or sent on.
    ``evaluate()`` checks that JSON against the ``Resume`` schema and records the outcome here,
    so a bad parse is visible without raising.
    """

    source_file: str
    data: Dict[str, Any]
    evaluation: Optional[SchemaEvaluation] = None

    def evaluate(self) -> SchemaEvaluation:
        try:
            Resume.model_validate(_load(self.data))
            self.evaluation = SchemaEvaluation(valid=True)
        except ValidationError as error:
            self.evaluation = SchemaEvaluation(valid=False, issues=[
                SchemaIssue(location=".".join(str(p) for p in e["loc"]), message=e["msg"], kind=e["type"])
                for e in error.errors()])
        return self.evaluation

    @property
    def is_valid(self) -> bool:
        return bool(self.evaluation and self.evaluation.valid)

    def resume(self) -> Resume:
        """The typed model. Raises ``ValidationError`` if the JSON does not fit the schema."""
        return Resume.model_validate(_load(self.data))
