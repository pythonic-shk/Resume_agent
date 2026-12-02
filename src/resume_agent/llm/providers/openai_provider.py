import json
import os
from typing import Any, Dict, List, Optional

from openai import OpenAI

from resume_agent.llm.base import LLM


class OpenAIProvider(LLM):
    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
    ) -> None:
        self.model = model
        self.client = OpenAI(
            api_key=api_key or os.environ["OPENAI_API_KEY"]
        )

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
    ) -> str:
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }

        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        response = self.client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content

        if not content:
            raise ValueError("OpenAI returned an empty response.")

        return content

    def generate_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }

        response = self.client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content

        if not content:
            raise ValueError("OpenAI returned an empty JSON response.")

        result = json.loads(content)

        if not isinstance(result, dict):
            raise ValueError("Expected the model to return a JSON object.")

        return result