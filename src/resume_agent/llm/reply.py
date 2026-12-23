"""Turning a model's text into a typed object. The schema sent with a request is not trusted to
have been enforced: every reply is validated here."""
from typing import Type, TypeVar

from pydantic import BaseModel, ValidationError

from resume_agent.llm.client import LlmError, LlmFailure, LlmResponse

M = TypeVar("M", bound=BaseModel)


def parse_reply(response: LlmResponse, model: Type[M]) -> M:
    text = response.text.strip()
    if text.startswith("```") and text.endswith("```"):  # some models fence their JSON
        text = text[3:-3].strip()
        if text[:4].lower() == "json":
            text = text[4:]
    try:
        return model.model_validate_json(text, strict=True)
    except ValidationError as error:
        raise LlmError(LlmFailure.BAD_REPLY, error.errors()[0]["msg"]) from error
