from .base import SectionContext, SectionRule
from .completeness import CompletenessRule, ResumeRule
from .content import ContactFormatRule, LeakageRule, TitleRule
from .dates import DateOrderRule, TotalExperienceRule
from .grounding import GroundingRule
from .references import ReferenceIdsRule, ReferenceOnPageRule, ReferencePresentRule


def default_section_rules():
    """The rules every section goes through, in this order."""
    return [ReferencePresentRule(), ReferenceOnPageRule(), ReferenceIdsRule(), GroundingRule(),
            DateOrderRule(), TotalExperienceRule(), ContactFormatRule(), TitleRule(), LeakageRule()]


def default_resume_rules():
    return [CompletenessRule()]
