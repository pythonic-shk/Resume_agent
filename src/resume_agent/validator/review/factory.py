"""Composition root of the review tier."""
from typing import Optional

from resume_agent.llm import LlmClient, LlmSettings
from resume_agent.llm.factory import build_llm_client
from resume_agent.validator.review.headings import HeadingCatalog
from resume_agent.validator.review.merged_jobs import MergedJobsTask
from resume_agent.validator.review.misfiled_lines import MisfiledLinesTask
from resume_agent.validator.review.misplaced_heading import MisplacedHeadingTask
from resume_agent.validator.review.reviewer import Reviewer


def build_reviewer(client: Optional[LlmClient] = None, settings: Optional[LlmSettings] = None,
                   catalog: Optional[HeadingCatalog] = None) -> Reviewer:
    # headings first: a swallowed section also distorts the jobs
    tasks = [MisplacedHeadingTask(catalog), MergedJobsTask(), MisfiledLinesTask()]
    return Reviewer(tasks, client or build_llm_client(settings))
