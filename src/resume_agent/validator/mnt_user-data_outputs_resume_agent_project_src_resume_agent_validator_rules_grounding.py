"""Turns the grounding result into issues."""
from typing import List

from resume_agent.model.validation import GroundingLevel, Issue, Severity
from resume_agent.validator.base import SectionContext, SectionRule


class GroundingRule(SectionRule):
    UNGROUNDED, MINOR, NOT_VERIFIABLE = "GROUND_UNGROUNDED", "GROUND_MINOR", "GROUND_NOT_VERIFIABLE"

    def check(self, ctx: SectionContext) -> List[Issue]:
        issues: List[Issue] = []
        unverifiable = [u for u in ctx.grounding.units if u.level == GroundingLevel.NOT_VERIFIABLE]
        if unverifiable:
            issues.append(Issue(
                code=self.NOT_VERIFIABLE, severity=ctx.settings.unverifiable_severity, section=ctx.name,
                message=f"{len(unverifiable)} piece(s) could not be checked: they are on a scanned page or "
                        "have no usable reference, so there is no text to compare with",
                evidence={"units": [u.label for u in unverifiable][:10]}))
        for unit in ctx.grounding.units:
            if unit.level == GroundingLevel.UNGROUNDED:
                issues.append(Issue(
                    code=self.UNGROUNDED, severity=Severity.ERROR, section=ctx.name, location=unit.label,
                    message=f"only {unit.ratio:.0%} of the words are in the PDF at the cited position",
                    evidence={"ratio": round(unit.ratio, 3), "missing": unit.missing}))
            elif unit.level == GroundingLevel.MINOR:
                issues.append(Issue(
                    code=self.MINOR, severity=Severity.WARNING, section=ctx.name, location=unit.label,
                    message=f"{unit.ratio:.0%} of the words are in the PDF at the cited position",
                    evidence={"ratio": round(unit.ratio, 3), "missing": unit.missing}))
        return issues
