"""Shared by the validator tests: parse each sample resume once, and a fake PDF."""
import copy
import datetime
import functools
from pathlib import Path
from typing import List, Sequence, Set, Tuple

from resume_agent.model.resume import RawResume
from resume_agent.model.source_reference import SourceReference
from resume_agent.parser.clock import FixedClock
from resume_agent.parser.factory import build_parser
from resume_agent.validator.normalizer import TextNormalizer
from resume_agent.validator.source_text import SourceText, SourceTextProvider

RESUMES = Path(__file__).parents[1] / "parser" / "resumes"
CASES = sorted(p.stem for p in RESUMES.glob("*.pdf"))
SCANNED = {"resume_1"}  # no text layer: grounding cannot be checked


def pdf(case: str) -> Path:
    return RESUMES / f"{case}.pdf"


@functools.lru_cache(maxsize=None)
def _parsed(case: str) -> RawResume:
    return build_parser(clock=FixedClock(datetime.date(2026, 12, 15))).parse(pdf(case))


def parsed(case: str) -> RawResume:
    """A private copy: tests may break it on purpose."""
    return copy.deepcopy(_parsed(case))


def with_data(case: str, change) -> RawResume:
    """The parsed resume after ``change(data)`` has modified its JSON (fault injection)."""
    raw = parsed(case)
    change(raw.data)
    return RawResume(source_file=raw.source_file, data=raw.data)


class FakeSource(SourceTextProvider):
    """A PDF that is just a string, so rules can be tested without any file."""

    def __init__(self, text: str = "", scanned: bool = False, pages: int = 1, size=(600.0, 800.0),
                 blocks=None):
        self._tokens, self._scanned = TextNormalizer().tokens(text), scanned
        self._pages, self._size, self._blocks = pages, size, blocks or {(0, 0): {0}}

    def read(self, references: Sequence[SourceReference]) -> SourceText:
        if self._scanned or not references:
            return SourceText(verifiable=False, reason="scan or no reference")
        return SourceText(tokens=list(self._tokens))

    def page_count(self) -> int:
        return self._pages

    def page_size(self, page_id: int) -> Tuple[float, float]:
        return self._size

    def has_text_layer(self, page_id: int) -> bool:
        return not self._scanned

    def lines_in_block(self, page_id: int, block_id: int) -> Set[int]:
        return self._blocks.get((page_id, block_id), set())


def ref(page=0, block=0, lines=(0,), bbox=(10.0, 10.0, 100.0, 30.0)) -> SourceReference:
    return SourceReference(page_id=page, block_id=block, line_ids=list(lines), bbox=list(bbox))


# these two samples use "@example.com" addresses, which the validator flags as placeholders
EXAMPLE_DOMAIN_CASES = ("two-column", "vivid-single")
# cv1 is a "John Doe" sample with 555-01xx numbers: flagged as template content
TEMPLATE_CASES = ("cv1",)
# this sample repeats its school under the name, which the validator flags
SCHOOL_IN_HEADER_CASES = ("resume_with_tables",)
