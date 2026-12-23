"""Rules about source_reference itself: is it there, is it on the page, does PyMuPDF know the block?"""
from typing import List

from resume_agent.model.validation import Issue, Severity
from resume_agent.validator.base import SectionContext, SectionRule


class ReferencePresentRule(SectionRule):
    """Every section, and every entry of an entry section, must say where it was read from."""

    code = "REF_MISSING"

    def check(self, ctx: SectionContext) -> List[Issue]:
        return [Issue(code=self.code, severity=Severity.ERROR, section=ctx.name, location=label,
                      message=f"{label} has no source_reference, so it cannot be checked against the PDF")
                for label, refs in ctx.holders if not refs]


class ReferenceOnPageRule(SectionRule):
    """The page must exist and the box must lie on it."""

    PAGE, BBOX = "REF_PAGE_INVALID", "REF_BBOX_OUT_OF_PAGE"

    def check(self, ctx: SectionContext) -> List[Issue]:
        issues: List[Issue] = []
        pages, slack = ctx.provider.page_count(), ctx.settings.bbox_tolerance
        for label, refs in ctx.holders:
            for n, ref in enumerate(refs):
                where = f"{label}, reference {n}"
                if not 0 <= ref.page_id < pages:
                    issues.append(Issue(code=self.PAGE, severity=Severity.ERROR, section=ctx.name, location=where,
                                        message=f"page_id {ref.page_id} does not exist (document has {pages} pages)",
                                        evidence={"page_id": ref.page_id, "pages": pages}))
                    continue
                width, height = ctx.provider.page_size(ref.page_id)
                x0, y0, x1, y1 = ref.bbox
                if not (x0 < x1 and y0 < y1 and x0 >= -slack and y0 >= -slack
                        and x1 <= width + slack and y1 <= height + slack):
                    issues.append(Issue(code=self.BBOX, severity=Severity.ERROR, section=ctx.name, location=where,
                                        message=f"bbox {ref.bbox} is empty or outside the {width:.0f}x{height:.0f} page",
                                        evidence={"bbox": ref.bbox}))
        return issues


class ReferenceIdsRule(SectionRule):
    """block_id / line_ids must exist in PyMuPDF's own numbering of the page.

    A warning, not an error: a different PyMuPDF version can number blocks differently, and the
    box (which the grounding check uses) is still right. Scans are skipped: their ids come from OCR.
    """

    code = "REF_ID_NOT_FOUND"

    def check(self, ctx: SectionContext) -> List[Issue]:
        issues: List[Issue] = []
        pages = ctx.provider.page_count()
        for label, refs in ctx.holders:
            for n, ref in enumerate(refs):
                if not 0 <= ref.page_id < pages or not ctx.provider.has_text_layer(ref.page_id):
                    continue
                lines = ctx.provider.lines_in_block(ref.page_id, ref.block_id)
                if not lines or not set(ref.line_ids) <= lines:
                    issues.append(Issue(
                        code=self.code, severity=Severity.WARNING, section=ctx.name, location=f"{label}, reference {n}",
                        message=f"block {ref.block_id} / lines {ref.line_ids} not found on page {ref.page_id}",
                        evidence={"block_id": ref.block_id, "line_ids": ref.line_ids}))
        return issues
