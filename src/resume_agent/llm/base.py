from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class LLM(ABC):
    """Abstract interface for language model providers."""

    @abstractmethod
    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Generate a text response."""
        raise NotImplementedError

    @abstractmethod
    def generate_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generate and return a JSON object."""
        raise NotImplementedError