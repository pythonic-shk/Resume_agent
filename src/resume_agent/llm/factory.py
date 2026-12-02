import os

from resume_agent.llm.base import LLM
from resume_agent.llm.providers.ollama_provider import OllamaProvider
from resume_agent.llm.providers.openai_provider import OpenAIProvider


def create_llm() -> LLM:
    provider = os.getenv("LLM_PROVIDER", "ollama").lower()

    if provider == "ollama":
        return OllamaProvider(
            model=os.getenv("LLM_MODEL", "gemma4:e4b")
        )

    if provider == "openai":
        model = os.getenv("LLM_MODEL")

        if not model:
            raise ValueError(
                "LLM_MODEL must be set when using OpenAI."
            )

        return OpenAIProvider(model=model)

    raise ValueError(
        "Unsupported LLM_PROVIDER. Use 'ollama' or 'openai'."
    )