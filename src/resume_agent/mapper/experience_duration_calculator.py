
import logging
from datetime import date, datetime
from typing import List, Optional, Tuple

from pydantic import BaseModel

from resume_agent.llm.base import LLM
from resume_agent.models.candidate import WorkExperience


logger = logging.getLogger(__name__)


class NormalizedMonth(BaseModel):
    """Normalized employment date returned by the LLM."""

    normalized_month: Optional[str] = None


class ExperienceDurationCalculator:
    """Calculates employment duration for each grouped position."""

    def __init__(self, llm: Optional[LLM] = None) -> None:
        self.llm = llm

    def calculate(
        self,
        work_experiences: List[WorkExperience],
        reference_date: Optional[date] = None,
    ) -> List[WorkExperience]:
        """
        Calculate duration in calendar months for each position.

        Uses deterministic parsing first. The LLM is used only when
        a non-empty date cannot be parsed deterministically.
        """

        reference_date = reference_date or date.today()

        for experience in work_experiences:

            start_text = self._get_value(experience.start_date_text)
            end_text = self._get_value(experience.end_date_text)
            is_current = self._is_current(experience.is_current)

            start_month = self._parse_month(start_text)

            if is_current:
                end_month = (
                    reference_date.year,
                    reference_date.month,
                )
            else:
                end_month = self._parse_month(end_text)

            # Use the LLM only when deterministic parsing fails.
            if start_month is None and start_text:
                start_month = self._normalize_with_llm(start_text)

            if end_month is None and end_text and not is_current:
                end_month = self._normalize_with_llm(end_text)

            experience.experience_in_months = self._calculate_months(
                start_month,
                end_month,
            )

        return work_experiences

    @staticmethod
    def _get_value(field) -> Optional[str]:
        if field is None:
            return None

        return field.value

    @staticmethod
    def _is_current(field) -> bool:
        if field is None or field.value is None:
            return False

        return field.value.strip().casefold() in (
            "true",
            "yes",
            "current",
            "present",
        )

    @staticmethod
    def _parse_month(
        date_text: Optional[str],
    ) -> Optional[Tuple[int, int]]:
        """Parse common employment date formats into (year, month)."""

        if not date_text:
            return None

        value = date_text.strip()

        formats = [
            "%b %Y",
            "%B %Y",
            "%b, %Y",
            "%B, %Y",
            "%Y-%m",
            "%m/%Y",
            "%m-%Y",
            "%Y/%m",
            "%Y-%m-%d",
            "%d %b %Y",
            "%d %B %Y",
        ]

        for date_format in formats:
            try:
                parsed = datetime.strptime(value, date_format)
                return parsed.year, parsed.month
            except ValueError:
                continue

        return None

    def _normalize_with_llm(
        self,
        date_text: str,
    ) -> Optional[Tuple[int, int]]:
        """Normalize an unusual date to YYYY-MM using the LLM."""

        if self.llm is None:
            return None

        messages = [
            {
                "role": "user",
                "content": (
                    "Normalize the employment date below into YYYY-MM.\n\n"
                    "Rules:\n"
                    "1. Use only the year and month explicitly supported "
                    "by the text.\n"
                    "2. Do not invent or assume a month.\n"
                    "3. If only a year is provided, return null.\n"
                    "4. If the date is ambiguous, return null.\n"
                    "5. Return only the structured JSON response.\n\n"
                    "Employment date:\n"
                    + date_text
                ),
            }
        ]

        try:
            response = self.llm.generate_json(
                messages=messages,
                temperature=0.0,
                schema=NormalizedMonth.model_json_schema(),
            )

            normalized = NormalizedMonth.model_validate_json(response)

            if not normalized.normalized_month:
                return None

            return self._parse_month(normalized.normalized_month)

        except Exception:
            logger.exception(
                "Unable to normalize employment date: %s",
                date_text,
            )
            return None

    @staticmethod
    def _calculate_months(
        start: Optional[Tuple[int, int]],
        end: Optional[Tuple[int, int]],
    ) -> Optional[int]:
        """Calculate calendar-month difference."""

        if start is None or end is None:
            return None

        start_year, start_month = start
        end_year, end_month = end

        total_months = (
            (end_year - start_year) * 12
            + (end_month - start_month)
        )

        if total_months < 0:
            return None

        return total_months
