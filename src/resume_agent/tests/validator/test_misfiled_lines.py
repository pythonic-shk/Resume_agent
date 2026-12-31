"""The profile review: only flagged profiles are asked about, and answers are checked."""
import json

import pytest

from resume_agent.llm import LlmResponse
from resume_agent.validator.review.base import Finding, ReviewRejected
from resume_agent.validator.review.misfiled_lines import MisfiledLinesTask

_FINDING = Finding(section="profile", location="details", lines=["Pune", "Angular", "MongoDB"])


def _verify(*labels):
    reply = json.dumps({"misfiled": [{"line": n, "section": s} for n, s in labels]})
    return MisfiledLinesTask().verify(_FINDING, LlmResponse(text=reply, model="fake"))


def test_labelled_lines_are_copied_into_blocks():
    blocks = _verify((3, "skills"), (2, "skills"))
    assert [(b.section, b.lines) for b in blocks] == [("skills", ["Angular", "MongoDB"])]


def test_nothing_misfiled_proposes_nothing():
    assert _verify() == []


@pytest.mark.parametrize("labels", [[(4, "skills")], [(2, "skills"), (2, "projects")]])
def test_impossible_line_numbers_are_rejected(labels):
    with pytest.raises(ReviewRejected):
        _verify(*labels)
