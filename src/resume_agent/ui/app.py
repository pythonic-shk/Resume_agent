"""The Streamlit page. Start it with: python -m resume_agent.ui"""
import hashlib
import os
from pathlib import Path

import streamlit as st

from resume_agent.llm import LlmSettings
from resume_agent.ui.feedback import FolderFeedbackStore
from resume_agent.ui.service import AnalysisService
from resume_agent.ui.view import render


def main() -> None:
    st.set_page_config(page_title="Resume agent")
    st.title("Resume agent")
    model = st.sidebar.text_input("Ollama model", LlmSettings().model)
    store = FolderFeedbackStore(Path(os.environ.get("RESUME_AGENT_FEEDBACK_DIR", "feedback")))
    upload = st.file_uploader("Resume (PDF)", type=["pdf"])
    if upload is None:
        return
    pdf = upload.getvalue()
    key = (hashlib.sha256(pdf).hexdigest(), upload.name, model)
    if st.session_state.get("key") != key:  # Streamlit reruns the script on every click
        try:
            with st.spinner("Reading and checking the resume..."):
                analysis = AnalysisService().analyse(pdf, upload.name, model)
        except Exception as error:  # a broken or unusual PDF must not end in a traceback
            st.error(f"Could not analyse this file: {type(error).__name__}: {error}")
            return
        st.session_state.update(key=key, analysis=analysis)
    render(st.session_state["analysis"], store)


main()
