
import re
from typing import Any, Dict, List, Optional


class EducationValidationError(ValueError):
    """Raised when education extraction fails validation."""


class EducationValidator:
    """
    Validate education fields, source evidence, and source references.

    By default, institution and degree are mandatory for each education
    record. Other fields are optional.

    A non-empty extracted value is accepted only when:
    1. It passes field-specific validation.
    2. It appears in the LLM-provided original_text.
    3. It has valid source references.
    4. The source references belong to the expected document, if supplied.
    """

    FIELD_NAMES = (
        "institution",
        "degree",
        "field_of_study",
        "start_date",
        "end_date",
        "grade",
    )

    def __init__(
        self,
        expected_document_id: Optional[str] = None,
        mandatory_fields: Optional[List[str]] = None,
    ) -> None:
        self.expected_document_id = expected_document_id
        self.mandatory_fields = set(
            mandatory_fields
            if mandatory_fields is not None
            else ["institution", "degree"]
        )

        unknown_fields = self.mandatory_fields - set(self.FIELD_NAMES)
        if unknown_fields:
            raise ValueError(
                "Unknown mandatory education fields: "
                + ", ".join(sorted(unknown_fields))
            )

    @staticmethod
    def _normalize_text(value: Any) -> Optional[str]:
        if not isinstance(value, str):
            return None

        value = re.sub(r"\s+", " ", value).strip()
        return value or None

    @staticmethod
    def _normalize_comparison(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().casefold()

    @staticmethod
    def _normalize_date(value: str) -> str:
        """Normalize common date separators for evidence comparison."""
        value = value.strip().casefold()
        value = re.sub(r"[\u2010-\u2015]", "-", value)
        value = re.sub(r"\s*[-/]\s*", "-", value)
        return re.sub(r"\s+", " ", value)

    @staticmethod
    def _is_valid_date(value: str) -> bool:
        """
        Accept common resume date formats without requiring a full date.

        Examples: 2020, 2020-05, May 2020, 05/2020,
        Present, Current.
        """
        value = value.strip()

        if re.fullmatch(r"\d{4}", value):
            year = int(value)
            return 1900 <= year <= 2100

        if re.fullmatch(r"\d{4}[-/]\d{1,2}", value):
            year, month = re.split(r"[-/]", value)
            return (
                1900 <= int(year) <= 2100
                and 1 <= int(month) <= 12
            )

        if re.fullmatch(r"\d{1,2}[-/]\d{4}", value):
            month, year = re.split(r"[-/]", value)
            return (
                1900 <= int(year) <= 2100
                and 1 <= int(month) <= 12
            )

        if re.fullmatch(
            r"(present|current|ongoing)",
            value,
            flags=re.IGNORECASE,
        ):
            return True

        if re.fullmatch(
            r"[A-Za-z]{3,9}\s+\d{4}",
            value,
        ):
            month, year = value.split()
            valid_months = {
                "jan", "january", "feb", "february",
                "mar", "march", "apr", "april",
                "may", "jun", "june", "jul", "july",
                "aug", "august", "sep", "sept", "september",
                "oct", "october", "nov", "november",
                "dec", "december",
            }
            return (
                month.casefold() in valid_months
                and 1900 <= int(year) <= 2100
            )

        return False

    def _validate_references(
        self,
        references: Any,
    ) -> List[Dict[str, Any]]:
        if not isinstance(references, list):
            return []

        valid_references = []
        seen = set()

        for reference in references:
            if not isinstance(reference, dict):
                continue

            document_id = reference.get("document_id")
            block_id = reference.get("block_id")
            original_text = reference.get("original_text")

            if not isinstance(document_id, str) or not document_id:
                continue

            if (
                self.expected_document_id is not None
                and document_id != self.expected_document_id
            ):
                continue

            if not isinstance(block_id, str) or not block_id:
                continue

            if not isinstance(original_text, str) or not original_text.strip():
                continue

            identity = (document_id, block_id)

            if identity in seen:
                continue

            seen.add(identity)
            valid_references.append(reference)

        return valid_references

    def _value_in_text(
        self,
        field_name: str,
        value: str,
        text: str,
    ) -> bool:
        """
        Verify that the extracted value occurs in the source text.

        Comparison is case-insensitive and whitespace-normalized.
        Date comparison also tolerates common separator differences.
        """
        if field_name in ("start_date", "end_date"):
            normalized_value = self._normalize_date(value)
            normalized_text = self._normalize_date(text)
        else:
            normalized_value = self._normalize_comparison(value)
            normalized_text = self._normalize_comparison(text)

        return bool(normalized_value) and (
            normalized_value in normalized_text
        )

    def _validate_field(
        self,
        field_name: str,
        field_data: Any,
    ) -> Dict[str, Any]:
        errors = []

        if not isinstance(field_data, dict):
            field_data = {}

        value = self._normalize_text(field_data.get("value"))
        try:
            original_text = field_data.get('source_references', [{}])[0].get("original_text", None)
        except (IndexError, TypeError):
            original_text = None

        if isinstance(original_text, str):
            original_texts = [original_text]
        elif isinstance(original_text, list):
            original_texts = [
                text for text in original_text
                if isinstance(text, str) and text.strip()
            ]
        else:
            original_texts = []

        references = self._validate_references(
            field_data.get("source_references", [])
        )

        if value is None:
            errors.append("Missing value.")
        else:
            if field_name in ("start_date", "end_date"):
                if not self._is_valid_date(value):
                    errors.append("Invalid date format.")

            if not original_texts:
                errors.append("Missing original_text evidence.")
            elif not any(
                self._value_in_text(field_name, value, text)
                for text in original_texts
            ):
                errors.append(
                    "Extracted value does not appear in original_text."
                )

            if not references:
                errors.append("No valid source references.")
            elif not any(
                self._value_in_text(
                    field_name,
                    value,
                    reference["original_text"],
                )
                for reference in references
            ):
                errors.append(
                    "Extracted value does not appear in referenced source text."
                )

        is_valid = not errors

        return {
            "value": value if is_valid else None,
            "original_text": original_text,
            "source_references": references if is_valid else [],
            "is_valid": is_valid,
            "validation_errors": errors,
        }

    def validate(
        self,
        education_data: Dict[str, Any],
    ) -> Dict[str, Any]:

        education_records = education_data

        if not isinstance(education_records, list):
            raise EducationValidationError(
                "'education' must be a list."
            )

        if not education_records:
            raise EducationValidationError(
                "No education records were extracted."
            )

        validated_records = []
        errors = []

        for index, record in enumerate(education_records):
            if not isinstance(record, dict):
                errors.append(
                    "Education record {} must be an object.".format(index)
                )
                continue

            validated_record = {}

            for field_name in self.FIELD_NAMES:
                validated_record[field_name] = self._validate_field(
                    field_name,
                    record.get(field_name),
                )

            for field_name in self.mandatory_fields:
                field = validated_record[field_name]

                if not field["is_valid"]:
                    errors.append(
                        "Education record {}, field '{}': {}".format(
                            index,
                            field_name,
                            "; ".join(field["validation_errors"]),
                        )
                    )

            validated_records.append(validated_record)

        if errors:
            raise EducationValidationError(
                "Education validation failed:\n- "
                + "\n- ".join(errors)
            )

        return {"education": validated_records}
