"""Schema tests: the parser's raw JSON against the Pydantic models, and the models themselves."""
import copy
import datetime
import functools
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from resume_agent.model import (Contact, Entry, ListSection, Profile, RawResume, Resume, SkillsSection,
                                SourceReference, TotalExperience, WorkExperienceEntry)
from resume_agent.parser import FixedClock, build_parser

HERE = Path(__file__).parent
CASES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "expected").glob("*.json"))}


@functools.lru_cache(maxsize=None)
def raw(case) -> RawResume:
    spec = CASES[case]
    clock = FixedClock(datetime.date.fromisoformat(spec["as_of"]))
    return build_parser(clock=clock).parse(HERE / "resumes" / spec["resume"])


# ---------------------------------------------------------------- the raw object
@pytest.mark.parametrize("case", CASES)
def test_raw_resume_is_evaluated_against_the_schema(case):
    result = raw(case)
    assert result.evaluation is not None, f"{case}: the parser did not evaluate its output"
    assert result.is_valid, f"{case}: schema issues: {[(i.location, i.message) for i in result.evaluation.issues]}"


@pytest.mark.parametrize("case", CASES)
def test_json_round_trips_through_the_models(case):
    """JSON -> Resume -> JSON gives the same JSON: nothing is lost or invented by the schema."""
    result = raw(case)
    again = json.loads(json.dumps(result.resume().model_dump(), default=str))
    assert again == json.loads(json.dumps(result.data, default=str)), f"{case}: schema changes the data"


@pytest.mark.parametrize("case", CASES)
def test_every_section_has_its_own_typed_model(case):
    resume = raw(case).resume()
    assert isinstance(resume.profile, Profile) and isinstance(resume.contact, Contact)
    for name in ("summary", "skills", "projects", "achievements", "certification", "interests"):
        section = getattr(resume, name)
        if section is not None:
            assert isinstance(section, ListSection) and type(section) is not ListSection, \
                f"{case}: {name} should use its own subclass, not the base ListSection"
    for entry in resume.work_experience or []:
        assert isinstance(entry, WorkExperienceEntry)


# ---------------------------------------------------------------- bad JSON is caught, not raised
def test_unknown_section_in_the_json_is_reported():
    broken = copy.deepcopy(raw("cv1").data)
    broken["skils"] = {"items": [], "source_reference": []}
    result = RawResume(source_file="x.pdf", data=broken)
    assert not result.evaluate().valid
    assert any(i.location == "skils" for i in result.evaluation.issues)


def test_wrong_type_in_the_json_is_reported():
    broken = copy.deepcopy(raw("cv1").data)
    broken["profile"]["name"] = 42
    result = RawResume(source_file="x.pdf", data=broken)
    assert not result.evaluate().valid
    assert any(i.location == "profile.name" for i in result.evaluation.issues)


def test_missing_required_part_is_reported():
    broken = copy.deepcopy(raw("cv1").data)
    del broken["contact"]
    assert not RawResume(source_file="x.pdf", data=broken).evaluate().valid


def test_bad_source_reference_is_reported():
    broken = copy.deepcopy(raw("cv1").data)
    broken["skills"]["source_reference"][0]["bbox"] = [1, 2, 3]  # needs four numbers
    result = RawResume(source_file="x.pdf", data=broken)
    assert not result.evaluate().valid
    assert any("bbox" in i.location for i in result.evaluation.issues)


# ---------------------------------------------------------------- the models on their own
def test_source_reference_rules():
    ok = SourceReference(page_id=0, block_id=3, line_ids=[0, 1], bbox=[1, 2, 3, 4])
    assert ok.bbox == [1.0, 2.0, 3.0, 4.0]
    for bad in ({"page_id": -1}, {"block_id": -1}, {"line_ids": []}, {"bbox": [1, 2, 3]}):
        with pytest.raises(ValidationError):
            SourceReference(**{"page_id": 0, "block_id": 0, "line_ids": [0], "bbox": [0, 0, 1, 1], **bad})


def test_optional_keys_are_left_out_not_null():
    """Same JSON shape as before: only the keys that have a value appear."""
    assert "type" not in Entry(dates="2020", lines=[]).model_dump()
    assert Entry(dates="2020", lines=[], type="highlights").model_dump()["type"] == "highlights"
    assert "address" not in Contact().model_dump()
    assert "months_if_latest_ongoing" not in TotalExperience(months=1, years=0.1, text="t", approximate=True).model_dump()


def test_sections_that_are_not_there_are_left_out():
    data = Resume(profile=Profile(), contact=Contact(), skills=SkillsSection(items=["x"])).model_dump()
    assert set(data) == {"profile", "contact", "skills", "warnings"}


def test_extra_fields_are_rejected():
    with pytest.raises(ValidationError):
        Profile(name="A", unexpected=1)


# ---------------------------------------------------------------- architecture
def test_models_do_not_depend_on_the_parser():
    """Dependency direction: parser -> model, never model -> parser."""
    for path in (HERE.parents[1] / "model").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "resume_agent.parser" not in text and "from ..parser" not in text, \
            f"{path.name} imports the parser"
