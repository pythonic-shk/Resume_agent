from resume_agent.validator.rules.base import SectionContext, SectionRule
from resume_agent.validator.rules.completeness import CompletenessRule, ResumeRule
from resume_agent.validator.rules.content import ContactFormatRule, LeakageRule, TitleRule
from resume_agent.validator.rules.dates import DateOrderRule, TotalExperienceRule
from resume_agent.validator.rules.anomalies import (EntryDatesRule, EntryShapeRule, FontShiftRule, PhoneLengthRule,
                                                   PossibleAddressRule, StrayContentRule, UnsectionedRule)
from resume_agent.validator.rules.evidence import (AmbiguousSectionRule, CutSectionRule, LinkTextRule, MisplacedContactRule, MergedEntryRule, MissedContactRule, MissedDatesRule, NameProminenceRule,
                                                   PageFurnitureRule, ProfileShapeRule, SplitDateRule, ValueShapeRule)
from resume_agent.validator.rules.grounding import GroundingRule
from resume_agent.validator.rules.references import ReferenceIdsRule, ReferenceOnPageRule, ReferencePresentRule


def default_section_rules():
    """The rules every section goes through, in this order."""
    return [ReferencePresentRule(), ReferenceOnPageRule(), ReferenceIdsRule(), GroundingRule(),
            DateOrderRule(), TotalExperienceRule(), ContactFormatRule(), TitleRule(), LeakageRule(),
            MissedDatesRule(), PageFurnitureRule(), MissedContactRule(), NameProminenceRule(),
            ProfileShapeRule(), ValueShapeRule(), SplitDateRule(), MergedEntryRule(), CutSectionRule(), MisplacedContactRule(), LinkTextRule(), AmbiguousSectionRule(), StrayContentRule(), EntryDatesRule(), EntryShapeRule(), FontShiftRule(),
            PossibleAddressRule(), PhoneLengthRule(), UnsectionedRule()]


def default_resume_rules():
    return [CompletenessRule()]
