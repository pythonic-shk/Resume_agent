from typing import Any, Dict, List, Optional, Type

from ollama import chat
from pydantic import BaseModel

from resume_agent.llm.base import LLM
from resume_agent.models.candidate import WorkExperienceList


class OllamaProvider(LLM):

    def __init__(
        self,
        model: str = "gemma4:e4b",
        num_ctx: int = 8192,
    ) -> None:
        self.model = model
        self.num_ctx = num_ctx

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
    ) -> str:

        options = {
            "temperature": temperature,
            "num_ctx": self.num_ctx,
        }

        if max_tokens is not None:
            options["num_predict"] = max_tokens

        response = chat(
            model=self.model,
            messages=messages,
            options=options,
        )

        content = response.message.content

        if not content:
            raise ValueError("Ollama returned an empty response.")

        return content

    def generate_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:

        options = {
            "temperature": temperature
        }

        response = chat(
            model=self.model,
            messages=messages,
            format=schema if schema else "json",
            options=options,
        )

        content = response.message.content

        if not content:
            raise ValueError("Ollama returned an empty JSON response.")

        return content

    def generate_json_with_thinking(
        self,
        messages: List[Dict[str, str]],
        response_model: Type[BaseModel],
        temperature: float = 0.1,
        num_ctx: Optional[int] = None,
        max_tokens: Optional[int] = None,
    ) -> str:

        options = {
            "temperature": temperature,
            "num_ctx": num_ctx if num_ctx is not None else self.num_ctx,
        }

        if max_tokens is not None:
            options["num_predict"] = max_tokens

        response = chat(
            model=self.model,
            messages=messages,
            format=response_model.model_json_schema(),
            think=True,
            options=options,
        )

        content = response.message.content

        if not content:
            raise ValueError(
                "Ollama returned an empty response with thinking enabled."
            )

        # Validate the structured JSON against the Pydantic model.
        validated_response = response_model.model_validate_json(content)

        return validated_response.model_dump_json()