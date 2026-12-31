"""The interface: the logic without a browser, and the page through Streamlit's test runner."""
import json
from pathlib import Path

import pytest

pytest.importorskip("langgraph")
pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest

import resume_agent.ui
from resume_agent.llm.fake import FakeLlmClient
from resume_agent.tests.validator.helpers import pdf, with_data
from resume_agent.tests.validator.review.faults import CASE, merge_jobs
from resume_agent.ui.__main__ import command
from resume_agent.ui.feedback import FolderFeedbackStore
from resume_agent.ui.presenter import ReportPresenter
from resume_agent.ui.service import AnalysisService
from resume_agent.workflow.factory import build_workflow

APP = str(Path(resume_agent.ui.__file__).parent / "app.py")


def service(fake=None, parser=None):
    return AnalysisService(lambda model: build_workflow(fake or FakeLlmClient(), parser=parser))


def clean(filename="two-column.pdf"):
    return service().analyse(Path(pdf(CASE)).read_bytes(), filename, "m")


def reviewed():
    class Broken:
        def parse(self, path):
            return with_data(CASE, merge_jobs)

    last = len(with_data(CASE, merge_jobs).data["work_experience"][0]["lines"])
    fake = FakeLlmClient(json.dumps({"jobs": [{"first": 1, "last": last}]}))
    return service(fake, Broken()).analyse(Path(pdf(CASE)).read_bytes(), "a.pdf", "m")


def test_analysis_and_presentation():
    analysis = clean("../../evil.pdf")
    assert analysis.filename == "evil.pdf" and analysis.data["profile"]["name"]
    presenter = ReportPresenter()
    # the sample's "@example.com" address is flagged as a placeholder
    assert presenter.headline(analysis.report) == ("valid with warnings", 87.6, True)
    assert [v.name for v in presenter.sections(analysis.report)] == list(analysis.report.sections)


def test_feedback_keeps_every_note(tmp_path):
    analysis, store = clean(), FolderFeedbackStore(tmp_path)
    first = store.save(analysis, "skills", " one ")
    assert store.save(analysis, "education", "two") == first and first.parent == tmp_path
    notes = json.loads((first / "notes.json").read_text(encoding="utf-8"))
    assert [(n["section"], n["note"]) for n in notes] == [("skills", "one"), ("education", "two")]
    assert (first / "resume.pdf").read_bytes() == analysis.pdf
    assert json.loads((first / "parsed.json").read_text(encoding="utf-8")) == analysis.data


def test_upload_shows_scores_and_saves_a_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUME_AGENT_FEEDBACK_DIR", str(tmp_path))
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.file_uploader[0].upload("two-column.pdf", Path(pdf(CASE)).read_bytes(), "application/pdf")
    at.run()
    assert not at.exception and [m.value for m in at.metric] == ["valid with warnings", "87.6"]
    at.text_input(key="note-skills").input("Go is missing")
    at.button(key="flag-skills").click().run()
    assert not at.exception and at.success
    saved, = tmp_path.iterdir()
    assert "Go is missing" in (saved / "notes.json").read_text(encoding="utf-8")


def test_a_broken_file_shows_an_error_not_a_traceback():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.file_uploader[0].upload("x.pdf", b"not a pdf", "application/pdf")
    at.run()
    assert not at.exception and at.error


def _page(analysis, root):
    from resume_agent.ui.feedback import FolderFeedbackStore
    from resume_agent.ui.view import render

    render(analysis, FolderFeedbackStore(root))


def test_review_results_are_shown(tmp_path):
    at = AppTest.from_function(_page, args=(reviewed(), tmp_path), default_timeout=120).run()
    assert not at.exception
    assert any("work" in s.value and "unchanged" in s.value for s in at.subheader)


def test_the_server_listens_only_on_this_machine():
    assert "--server.address=localhost" in command(Path("app.py"))
