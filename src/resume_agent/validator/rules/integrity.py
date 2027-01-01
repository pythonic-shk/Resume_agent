"""Checks on the file itself: hidden or odd characters, overlaps, template text, lost text.

These look at the PDF independently of the sections the parser produced.
"""
import io
import re
from abc import ABC, abstractmethod
from typing import List

from resume_agent.model.validation import Issue, Severity


def _issue(code, message, severity=Severity.WARNING) -> Issue:
    return Issue(code=code, severity=severity, message=message)


def _values(resume) -> str:
    def walk(v):
        if isinstance(v, dict):
            return " ".join(walk(x) for k, x in v.items() if k != "source_reference")
        if isinstance(v, list):
            return " ".join(walk(x) for x in v)
        return v if isinstance(v, str) else ""
    return walk(resume.model_dump())


class DocumentRule(ABC):
    @abstractmethod
    def check(self, resume, provider) -> List[Issue]: ...


class HiddenTextRule(DocumentRule):
    """Text a reader cannot see still reaches the parser and any model: a route for injected instructions."""

    def check(self, resume, provider):
        found = [t for page in range(provider.page_count()) for t in provider.hidden_text(page)]
        if not found:
            return []
        return [_issue("HIDDEN_TEXT", f"{len(found)} piece(s) of invisible or unreadably small text, e.g. "
                       f"{found[0][:60]!r}", Severity.ERROR)]


class CharacterRule(DocumentRule):
    _DIRECTION = re.compile("[\u202a-\u202e\u2066-\u2069]")
    _PADDING = re.compile("[\u200b-\u200d\u2060\ufeff]")
    _CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")
    _GARBLED = re.compile("[\ufffd\ue000-\uf8ff]")
    MAX_PADDING = 5

    def check(self, resume, provider):
        page = " ".join(provider.page_text(p) for p in range(provider.page_count()))
        issues = []
        if (self._DIRECTION.search(page) or len(self._PADDING.findall(page)) > self.MAX_PADDING
                or self._CONTROL.search(_values(resume))):
            issues.append(_issue("CONTROL_CHAR_ANOMALY",
                                 "direction overrides, zero-width padding or control characters in the text"))
        if self._GARBLED.search(_values(resume)):
            issues.append(_issue("GARBLED_TEXT", "characters that could not be decoded are in the output"))
        return issues


class TemplateTextRule(DocumentRule):
    _PHRASES = re.compile(r"lorem ipsum|dolor sit amet|consectetur adipiscing|your name here|sample resume|"
                          r"resume (?:template|sample)|(?:novoresume|zety|resume\.io|enhancv)\b", re.I)
    _SAMPLE_NAMES = ("john doe", "doe john", "jane doe", "jake ryan", "your name", "first last")

    def check(self, resume, provider):
        page = " ".join(provider.page_text(p) for p in range(provider.page_count()))
        found = self._PHRASES.search(page)
        name = " ".join((resume.profile.name or "").casefold().split())
        if found or name in self._SAMPLE_NAMES:
            return [_issue("TEMPLATE_CONTENT", f"looks like a template or sample: {found[0] if found else name}")]
        return []


class LayoutIntegrityRule(DocumentRule):
    """Words printed over each other, or cut off by the page edge."""

    def check(self, resume, provider):
        issues = []
        for page in range(provider.page_count()):
            overlapped, clipped = provider.overlapping_words(page), provider.clipped_words(page)
            if len(overlapped) >= 3:
                issues.append(_issue("TEXT_OVERLAP", f"page {page + 1}: words printed over each other, "
                                     f"e.g. {overlapped[0][:40]!r}"))
            if clipped:
                issues.append(_issue("TEXT_CLIPPED", f"page {page + 1}: text runs past the page edge: "
                                     f"{clipped[0][:40]!r}"))
        return issues


class SectionOverlapRule(DocumentRule):
    """Two sections cited from the same area of the page: columns may have bled into each other."""

    SHARE = 0.5
    SKIP = ("profile", "contact", "unnamed")

    def check(self, resume, provider):
        boxes = []
        for name in type(resume).model_fields:
            value = getattr(resume, name)
            if name in self.SKIP or name == "others" or name == "warnings" or value is None:
                continue
            for holder in value if isinstance(value, list) else [value]:
                boxes += [(name, ref.page_id, ref.bbox, tuple(ref.line_ids), ref.block_id)
                          for ref in holder.source_reference]
        for i, (a, page, box, lines, block) in enumerate(boxes):
            for b, other_page, other, other_lines, other_block in boxes[i + 1:]:
                if a == b or page != other_page or (block, lines) == (other_block, other_lines):
                    continue
                width = min(box[2], other[2]) - max(box[0], other[0])
                height = min(box[3], other[3]) - max(box[1], other[1])
                smaller = min((box[2] - box[0]) * (box[3] - box[1]), (other[2] - other[0]) * (other[3] - other[1]))
                if width > 0 and height > 0 and smaller > 0 and width * height / smaller > self.SHARE:
                    return [_issue("SECTION_OVERLAP", f"{a} and {b} were read from the same area of page {page + 1}")]
        return []


class OcrQualityRule(DocumentRule):
    MIN_CONFIDENCE = 55.0

    def check(self, resume, provider):
        scores = [s for s in (provider.ocr_confidence(p) for p in range(provider.page_count())) if s is not None]
        if scores and min(scores) < self.MIN_CONFIDENCE:
            return [_issue("OCR_LOW_CONFIDENCE", f"scanned text read with {min(scores):.0f}% confidence")]
        return []


def default_document_rules() -> List[DocumentRule]:
    return [HiddenTextRule(), CharacterRule(), TemplateTextRule(), LayoutIntegrityRule(), SectionOverlapRule(),
            OcrQualityRule()]
