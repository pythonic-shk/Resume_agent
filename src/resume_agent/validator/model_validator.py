import logging
from typing import Type, TypeVar

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class ModelValidator:
    """Validates LLM JSON responses using Pydantic models."""

    @staticmethod
    def validate(raw_json: str, model: Type[T]) -> T:
        try:
            return model.model_validate_json(raw_json)

        except ValidationError:
            logger.exception(
                "Validation failed for model: %s",
                model.__name__,
            )
            raise