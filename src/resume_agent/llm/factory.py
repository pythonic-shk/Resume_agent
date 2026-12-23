"""Builds the configured client. A new server is one new ``LlmClient`` class, registered here."""
from typing import Callable, Dict, Optional

from resume_agent.llm.client import LlmClient
from resume_agent.llm.config import LlmSettings
from resume_agent.llm.ollama import OllamaClient

_PROVIDERS: Dict[str, Callable[[LlmSettings], LlmClient]] = {"ollama": OllamaClient}


def register_provider(name: str, builder: Callable[[LlmSettings], LlmClient]) -> None:
    _PROVIDERS[name] = builder


def build_llm_client(settings: Optional[LlmSettings] = None) -> LlmClient:
    settings = settings or LlmSettings()
    if settings.provider not in _PROVIDERS:
        raise ValueError(f"unknown LLM provider {settings.provider!r}; known: {', '.join(sorted(_PROVIDERS))}")
    return _PROVIDERS[settings.provider](settings)
