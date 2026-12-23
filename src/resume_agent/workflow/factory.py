"""Composition root: the one place that wires the parser, the validator and the model together."""
from typing import Optional

from resume_agent.llm import LlmClient, LlmSettings
from resume_agent.parser.config import Vocabulary
from resume_agent.parser.factory import build_parser
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.factory import build_validator
from resume_agent.validator.review import HeadingCatalog, build_reviewer
from resume_agent.validator.review.scoring import ReviewScorer
from resume_agent.workflow.graph import ResumeWorkflow
from resume_agent.workflow.steps import ResumeSteps


def build_steps(client: Optional[LlmClient] = None, llm: Optional[LlmSettings] = None,
                settings: Optional[ValidatorSettings] = None, parser=None) -> ResumeSteps:
    settings = settings or ValidatorSettings()
    catalog = HeadingCatalog(Vocabulary().sections)  # the parser's heading keywords
    return ResumeSteps(parser or build_parser(), build_validator(settings),
                       build_reviewer(client, llm, catalog), ReviewScorer(settings))


def build_workflow(client: Optional[LlmClient] = None, llm: Optional[LlmSettings] = None,
                   settings: Optional[ValidatorSettings] = None, parser=None) -> ResumeWorkflow:
    return ResumeWorkflow(build_steps(client, llm, settings, parser))
