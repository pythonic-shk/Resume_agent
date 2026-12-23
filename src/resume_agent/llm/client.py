"""What the rest of the code knows about a language model."""
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel


class LlmFailure(str, Enum):
    UNAVAILABLE = "unavailable"  # no server, unknown model, request refused
    TIMEOUT = "timeout"
    TRUNCATED = "truncated"  # stopped at the output limit: the answer is incomplete
    BAD_REPLY = "bad_reply"  # not JSON, or not the requested shape


class LlmError(Exception):
    def __init__(self, failure: LlmFailure, detail: str):
        super().__init__(f"{failure.value}: {detail}")
        self.failure, self.detail = failure, detail


class LlmRequest(BaseModel):
    system: str
    prompt: str
    reply_schema: Dict[str, Any]  # JSON schema the reply must follow
    timeout_seconds: Optional[float] = None  # None: the client's setting


class LlmTimings(BaseModel):
    total_seconds: float = 0.0
    first_token_seconds: Optional[float] = None
    load_seconds: Optional[float] = None
    prompt_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    tokens_per_second: Optional[float] = None


class LlmResponse(BaseModel):
    text: str
    model: str
    timings: LlmTimings = LlmTimings()


class LlmClient(ABC):
    @abstractmethod
    def complete(self, request: LlmRequest) -> LlmResponse:
        """One answer to one request. Raises ``LlmError``; never returns a partial answer."""
