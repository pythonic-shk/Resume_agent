"""A scripted ``LlmClient`` for tests: no server, no model."""
from typing import List, Union

from resume_agent.llm.client import LlmClient, LlmError, LlmRequest, LlmResponse


class FakeLlmClient(LlmClient):
    def __init__(self, *replies: Union[str, LlmError]):
        self._replies = list(replies)
        self.requests: List[LlmRequest] = []

    def complete(self, request: LlmRequest) -> LlmResponse:
        self.requests.append(request)
        if not self._replies:
            raise AssertionError("the fake client was called more often than it was scripted for")
        reply = self._replies.pop(0)
        if isinstance(reply, LlmError):
            raise reply
        return LlmResponse(text=reply, model="fake")
