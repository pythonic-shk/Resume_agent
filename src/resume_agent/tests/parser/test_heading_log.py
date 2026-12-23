"""The heading log: always created, and it adds to the file instead of overwriting it."""
import json
from pathlib import Path

from resume_agent.parser.factory import build_parser

RESUMES = Path(__file__).parent / "resumes"


def test_log_file_is_created_even_when_every_heading_is_known(tmp_path):
    log = tmp_path / "logs" / "headings.jsonl"  # the folder does not exist yet either
    build_parser().parse(RESUMES / "cv1.pdf", heading_log=str(log))
    assert log.exists(), "--log must always leave a file behind"
    assert log.read_text() == ""


def test_log_lists_unrecognised_headings_and_appends(tmp_path):
    import pymupdf
    pdf = tmp_path / "unknown.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    y = 60
    for text, size, bold in (("Ravi Kumar", 20, True), ("Summary", 13, True), ("Builds systems.", 11, False),
                             ("Where I Volunteer", 13, True), ("Teaching at a shelter.", 11, False)):
        page.insert_text((40, y), text, fontsize=size, fontname="hebo" if bold else "helv")
        y += size + 9
    doc.save(pdf)

    log = tmp_path / "headings.jsonl"
    parser = build_parser()
    parser.parse(pdf, heading_log=str(log))
    parser.parse(pdf, heading_log=str(log))
    records = [json.loads(line) for line in log.read_text().splitlines()]
    assert len(records) == 2, "the second run should add a line, not replace the first"
    assert records[0]["heading"] == "Where I Volunteer" and records[0]["file"] == str(pdf)
