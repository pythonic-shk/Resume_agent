from resume_agent.validator.base import SectionContext, SectionRule
from resume_agent.validator.grounding import GroundingRule
from resume_agent.validator.references import ReferenceIdsRule, ReferenceOnPageRule, ReferencePresentRule


def default_section_rules():
    """The rules every section goes through, in this order."""
    return [ReferencePresentRule(), ReferenceOnPageRule(), ReferenceIdsRule(), GroundingRule()]
