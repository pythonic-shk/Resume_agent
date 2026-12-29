"""Drawing one analysis. Text from a resume is shown with ``st.text``, never as Markdown."""
import json
import re

import streamlit as st

from resume_agent.ui.feedback import FeedbackStore
from resume_agent.ui.presenter import ReportPresenter
from resume_agent.ui.service import Analysis

WHOLE = "whole resume"


def _plain(text: str) -> str:
    return re.sub(r"([\\`*_\[\]<>#:$~|])", r"\\\1", text)


def _flag(analysis: Analysis, store: FeedbackStore, section: str) -> None:
    note = st.text_input("What should it have been?", key=f"note-{section}")
    if st.button("This is wrong", key=f"flag-{section}"):
        try:
            st.success(f"Saved to {store.save(analysis, section, note)}")
        except (OSError, ValueError) as error:
            st.error(f"Could not save: {error}")


def render(analysis: Analysis, store: FeedbackStore, presenter: ReportPresenter = ReportPresenter()) -> None:
    report = analysis.report
    status, score, verified = presenter.headline(report)
    left, right = st.columns(2)
    left.metric("Status", status)
    right.metric("Confidence", "none" if score is None else f"{score:.1f}")
    if score is not None and not verified:
        st.warning("Unverified: some text could not be compared with the PDF.")
    for note in presenter.general_notes(report):
        st.text(note)

    checks, review, parsed = st.tabs(["Sections", "Model review", "Parsed JSON"])
    with checks:
        for view in presenter.sections(report):
            shown = "no score" if view.score is None else f"{view.score:.1f}"
            with st.expander(f"{_plain(view.name)} · {view.status} · {shown}"):
                st.caption("Grounding: not available" if view.grounding is None
                           else f"Grounding: {view.grounding:.1f}%")
                for note in view.notes:
                    st.text(note)
                st.json(analysis.data.get(view.name, {}), expanded=False)
                _flag(analysis, store, view.name)
        with st.expander("Something is missing or wrong elsewhere"):
            _flag(analysis, store, WHOLE)
    with review:
        if not report.reviews:
            st.write("Not needed: nothing was flagged for the model.")
        for result in report.reviews:
            st.subheader(f"{_plain(result.section)}: {result.outcome.value}")
            st.text(f"{result.task.replace('_', ' ')}, {result.location}. {result.message}")
            for block in result.proposal:
                st.caption(f"Proposed {_plain(block.section)} block")
                st.text("\n".join(block.lines))
    with parsed:
        st.download_button("Download parsed JSON", json.dumps(analysis.data, indent=2, ensure_ascii=False),
                           file_name=f"{analysis.filename}.json", mime="application/json")
        st.json(analysis.data, expanded=1)
