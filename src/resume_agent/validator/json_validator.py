
# src/resume_agent/validator/json_validator.py

import json
from typing import Any, Dict


class JsonValidator:
    """Parse a JSON response and report syntax errors."""

    def parse(self, raw_response: str) -> Dict[str, Any]:
        if not raw_response or not raw_response.strip():
            raise ValueError("LLM returned an empty response")

        try:
            result = json.loads(raw_response)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "Invalid JSON at line {}, column {}: {}".format(
                    exc.lineno, exc.colno, exc.msg
                )
            )

        if not isinstance(result, dict) and not isinstance(result, list):
            raise ValueError("Expected a JSON object")

        return result
