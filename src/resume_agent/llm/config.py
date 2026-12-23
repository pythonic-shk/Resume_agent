"""Settings of the LLM tier. Any Ollama model works: the name is just a setting."""
from pydantic import BaseModel, ConfigDict, Field


class LlmSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider: str = "ollama"  # which client build_llm_client() creates
    model: str = "gemma4:e4b"  # any model the provider serves
    base_url: str = "http://localhost:11434"
    timeout_seconds: float = Field(60.0, gt=0)  # one call, model already loaded
    soft_timeout_seconds: float = Field(30.0, gt=0)  # slower than this is reported, not failed
    load_timeout_seconds: float = Field(300.0, gt=0)  # the first call also loads the model
    keep_alive: str = "30m"
    context_tokens: int = Field(8192, gt=0)
    max_output_tokens: int = Field(600, gt=0)
    temperature: float = 0.0
    think: bool = False
