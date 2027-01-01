"""The validator on the sample resumes: golden results, broken results it must catch, repeatability."""
import ast
import functools
import json
from pathlib import Path

import pytest

from resume_agent.model.resume import RawResume
from resume_agent.model.validation import GroundingLevel, Severity, Status
from resume_agent.validator.factory import build_validator

from resume_agent.tests.validator.helpers import TEMPLATE_CASES, EXAMPLE_DOMAIN_CASES, SCHOOL_IN_HEADER_CASES, CASES, SCANNED, parsed, pdf, with_data

TEXT_CASES = [c for c in CASES if c not in SCANNED]


@functools.lru_cache(maxsize=None)
def report(case):
    return build_validator().validate(parsed(case), pdf(case))


def problems(rep, code=None, section=None):
    return [i for i in rep.all_issues() if (code is None or i.code == code) and (section is None or i.section == section)]


# ---------------------------------------------------------------- golden: correct parses pass
@pytest.mark.parametrize("case", TEXT_CASES)
def test_a_correct_parse_has_no_warnings_or_errors(case):
    rep = report(case)
    found = [(i.section, i.code, i.location) for i in rep.all_issues()]
    if case in EXAMPLE_DOMAIN_CASES:
        assert set(found) == {("contact", "PLACEHOLDER_VALUE", "contact")}, f"{case}: {found}"
        return
    if case in TEMPLATE_CASES:
        codes = {code for _, code, _ in found} | {i.code for i in rep.issues}
        assert codes == {"PLACEHOLDER_VALUE", "TEMPLATE_CONTENT"}, f"{case}: {codes}"
        return
    if case in SCHOOL_IN_HEADER_CASES:
        assert found == [("profile", "EDUCATION_IN_PROFILE", "details")], f"{case}: {found}"
        return
    assert rep.status == Status.VALID and not found, f"{case}: {found}"


@pytest.mark.parametrize("case", TEXT_CASES)
def test_every_section_is_fully_grounded(case):
    for name, section in report(case).sections.items():
        assert section.grounding.verifiable, f"{case}/{name}"
        assert section.grounding.percent == 100.0, f"{case}/{name}: {section.grounding.percent}%"


@pytest.mark.parametrize("case", sorted(SCANNED))
def test_a_scan_is_reported_as_unverified_never_as_valid(case):
    rep = report(case)
    assert rep.status == Status.VALID_WITH_WARNINGS
    assert {i.code for i in rep.all_issues()} == {"GROUND_NOT_VERIFIABLE"}, "nothing else may be wrong"
    for name, section in rep.sections.items():
        assert section.grounding.verifiable is False and section.grounding.percent is None, f"{case}/{name}"
        assert any(i.code == "GROUND_NOT_VERIFIABLE" for i in section.issues), f"{case}/{name}"


def test_every_parsed_section_is_validated():
    rep = report("two-column")
    data = parsed("two-column").data
    assert set(rep.sections) == {k for k in data if k != "warnings"}


def test_the_report_keeps_the_parsed_section_untouched():
    rep = report("cv1")
    assert rep.section("profile").value.name == "John Doe"
    assert json.loads(json.dumps(rep.section("skills").value.model_dump())) == parsed("cv1").data["skills"]


# ---------------------------------------------------------------- broken results are caught
def test_an_invented_skill_is_caught():
    rep = build_validator().validate(with_data("two-column", lambda d: d["skills"]["items"].append("Rust")), pdf("two-column"))
    issue = problems(rep, "GROUND_UNGROUNDED", "skills")[0]
    assert issue.evidence["missing"] == ["rust"] and rep.section("skills").status == Status.NEEDS_REVIEW
    assert rep.status == Status.NEEDS_REVIEW
    assert rep.section("education").status == Status.VALID  # one section's fault stays in that section


def test_a_leaked_referee_phone_number_is_caught():
    rep = build_validator().validate(with_data("resume_with_tables", lambda d: d["contact"]["phones"].append("8954386690")),
                                     pdf("resume_with_tables"))
    assert problems(rep, "GROUND_UNGROUNDED", "contact")


def test_a_wrong_year_is_caught():
    def change(d):
        d["work_experience"][0]["lines"] = [l.replace("2024", "2019") for l in d["work_experience"][0]["lines"]]
    rep = build_validator().validate(with_data("two-column", change), pdf("two-column"))
    hits = problems(rep, section="work_experience")
    assert hits and "2019" in hits[0].evidence["missing"]


def test_lines_moved_into_the_wrong_job_are_caught():
    def swap(d):
        a, b = d["work_experience"][0], d["work_experience"][1]
        a["lines"], b["lines"] = b["lines"], a["lines"]
    rep = build_validator().validate(with_data("two-column", swap), pdf("two-column"))
    bad = {i.location.split(":")[0] for i in problems(rep, "GROUND_UNGROUNDED", "work_experience")}
    assert len(bad) >= 2 and rep.section("work_experience").status == Status.NEEDS_REVIEW


def test_a_citation_pointing_at_the_wrong_place_is_caught():
    def move(d):  # the box is on the page, but the section's text is not there
        for r in d["skills"]["source_reference"]:
            r["bbox"] = [r["bbox"][0], 700.0, r["bbox"][2], 720.0]
    rep = build_validator().validate(with_data("two-column", move), pdf("two-column"))
    assert problems(rep, "GROUND_UNGROUNDED", "skills")


def test_missing_source_reference_is_caught():
    rep = build_validator().validate(with_data("cv1", lambda d: d["skills"].update(source_reference=[])), pdf("cv1"))
    assert problems(rep, "REF_MISSING", "skills")


def test_an_entry_without_its_own_reference_is_caught():
    rep = build_validator().validate(
        with_data("cv1", lambda d: d["work_experience"][0].update(source_reference=[])), pdf("cv1"))
    assert [i.location for i in problems(rep, "REF_MISSING", "work_experience")] == ["entry 0"]


def test_a_page_that_does_not_exist_is_caught():
    def change(d):
        d["skills"]["source_reference"][0]["page_id"] = 99
    rep = build_validator().validate(with_data("cv1", change), pdf("cv1"))
    assert problems(rep, "REF_PAGE_INVALID", "skills")


def test_a_box_off_the_page_is_caught():
    def change(d):
        d["skills"]["source_reference"][0]["bbox"] = [0.0, 0.0, 5000.0, 20.0]
    rep = build_validator().validate(with_data("cv1", change), pdf("cv1"))
    assert problems(rep, "REF_BBOX_OUT_OF_PAGE", "skills")


def test_an_unknown_block_id_is_only_a_warning():
    def change(d):
        d["skills"]["source_reference"][0]["block_id"] = 9999
    rep = build_validator().validate(with_data("cv1", change), pdf("cv1"))
    assert problems(rep, "REF_ID_NOT_FOUND", "skills") and rep.section("skills").status == Status.VALID_WITH_WARNINGS
    assert rep.section("skills").grounding.percent == 100.0  # the box is still right


def test_json_that_does_not_fit_the_schema_is_rejected():
    rep = build_validator().validate(with_data("cv1", lambda d: d["profile"].update(name=42)), pdf("cv1"))
    assert rep.status == Status.REJECTED and rep.sections == {}
    assert any(i.code == "SCHEMA_INVALID" and i.location == "profile.name" for i in rep.issues)


# ---------------------------------------------------------------- repeatable, and well layered
@pytest.mark.parametrize("case", ["two-column", "deedy_resume"])
def test_the_same_input_gives_the_same_report(case):
    first = build_validator().validate(parsed(case), pdf(case)).model_dump(mode="json")
    second = build_validator().validate(parsed(case), pdf(case)).model_dump(mode="json")
    assert first == second


def _imports(path: Path, src: Path) -> set:
    """Absolute names of everything a file imports (relative imports resolved)."""
    package = list(path.relative_to(src).with_suffix("").parts[:-1])
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = package[:len(package) - node.level + 1] if node.level else []
            found.add(".".join(base + ([node.module] if node.module else [])))
    return found


def test_dependency_direction():
    """model <- parser and model <- validator. The validator core never imports the parser,
    and the model imports neither."""
    root = Path(__file__).parents[2]
    src = root.parent
    for path in (root / "validator").rglob("*.py"):
        if path.name == "cli.py":  # an entry point may wire both
            continue
        bad = {m for m in _imports(path, src) if m.startswith("resume_agent.parser")}
        assert not bad, f"{path.name} imports the parser: {bad}"
    for path in (root / "model").glob("*.py"):
        bad = {m for m in _imports(path, src) if m.startswith(("resume_agent.parser", "resume_agent.validator"))}
        assert not bad, f"{path.name} imports {bad}"


def test_cli_exit_codes_and_summary(capsys):
    from resume_agent.validator.cli import main
    assert main([str(pdf("cv1"))]) == 1  # warnings: a template-like sample
    out = capsys.readouterr().out
    assert "cv1.pdf: valid_with_warnings" in out and "skills" in out and "grounding 100.0%" in out
    assert main(["no_such_file.pdf"]) == 2
