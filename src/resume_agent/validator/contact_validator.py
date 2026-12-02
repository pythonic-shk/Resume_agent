
import re
from typing import Any, Dict, List, Optional

class ContactValidationError(ValueError):
    pass

class ContactValidator:
    """Validate contact values and verify their original-text evidence."""

    def __init__(self, expected_document_id: Optional[str] = None,
                 mandatory_fields:Optional[str] = None) -> None:
        
        self.expected_document_id = expected_document_id
        self.mandatory_fields = set(
        mandatory_fields or ["email", "phone"]
    )

    @staticmethod
    def _normalize_text(value: Any) -> Optional[str]:
        if not isinstance(value, str):
            return None

        value = value.strip()
        return value or None

    @staticmethod
    def _normalize_email(value: str) -> str:
        return value.strip().casefold()

    @staticmethod
    def _normalize_phone(value: str) -> str:
        # Ignore formatting differences, but retain the digits.
        return re.sub(r"\D", "", value)

    @staticmethod
    def _normalize_location(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().casefold()

    @staticmethod
    def _is_valid_email(value: str) -> bool:
        return bool(
            re.fullmatch(
                r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
                r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
                value,
            )
        )

    @staticmethod
    def _is_valid_phone(value: str) -> bool:
        digits = re.sub(r"\D", "", value)
        return (
            7 <= len(digits) <= 15
            and bool(re.fullmatch(r"[+0-9().\-\s]+", value))
        )

    @staticmethod
    def _is_valid_url(value: str) -> bool:
        from urllib.parse import urlparse

        try:
            parsed = urlparse(value)
            return (
                parsed.scheme.lower() in ("http", "https")
                and bool(parsed.hostname)
                and "." in parsed.hostname
                and " " not in value
            )
        except ValueError:
            return False

    def _validate_references(
        self,
        references: Any,
    ) -> List[Dict[str, Any]]:
        if not isinstance(references, list):
            return []

        valid = []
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
            valid.append(reference)

        return valid

    def _value_appears_in_original_text(
        self,
        field_name: str,
        value: str,
        original_texts: List[str],
    ) -> bool:
        """
        Verify the extracted value against the original_text returned
        by the LLM. This is a separate check from source-reference
        validation.
        """
        if field_name == "email":
            normalized_value = self._normalize_email(value)
            return any(
                normalized_value in self._normalize_email(text)
                for text in original_texts
            )

        if field_name == "phone":
            normalized_value = self._normalize_phone(value)
            if not normalized_value:
                return False

            return any(
                normalized_value in self._normalize_phone(text)
                for text in original_texts
            )

        if field_name == "location":
            normalized_value = self._normalize_location(value)
            return any(
                normalized_value in self._normalize_location(text)
                for text in original_texts
            )

        if field_name == "url":
            normalized_value = value.strip().rstrip("/").casefold()

            for text in original_texts:
                candidate = text.strip().rstrip("/").casefold()

                if normalized_value in candidate:
                    return True

                # Allow a resume to contain a URL without its scheme.
                without_scheme = re.sub(
                    r"^https?://",
                    "",
                    normalized_value,
                )
                if without_scheme and without_scheme in candidate:
                    return True

            return False

        # For other text fields, use normalized substring matching.
        normalized_value = re.sub(r"\s+", " ", value).strip().casefold()

        return any(
            normalized_value
            in re.sub(r"\s+", " ", text).strip().casefold()
            for text in original_texts
        )

    def _validate_field(
        self,
        field_name: str,
        field_data: Any,
    ) -> Dict[str, Any]:
        if not isinstance(field_data, dict):
            return {
                "value": None,
                "source_references": [],
                "is_valid": False,
                "validation_errors": ["Field must be an object."],
            }

        value = self._normalize_text(field_data.get("value"))
        raw_original_texts = field_data.get('source_references', [{}])[0].get("original_text", None)

        if isinstance(raw_original_texts, str):
            raw_original_texts = [raw_original_texts]
        print(f"Raw original_texts for field '{field_name}': {raw_original_texts}")
        original_texts = (
            [
                text.strip()
                for text in raw_original_texts
                if isinstance(text, str) and text.strip()
            ]
            if isinstance(raw_original_texts, list)
            else []
        )

        references = self._validate_references(
            field_data.get("source_references", [])
        )

        errors = []

        if value is None:
            errors.append("Missing value.")
        else:
            if field_name == "email" and not self._is_valid_email(value):
                errors.append("Invalid email format.")

            elif field_name == "phone" and not self._is_valid_phone(value):
                errors.append("Invalid phone format.")

            elif field_name == "url" and not self._is_valid_url(value):
                errors.append("Invalid URL format.")

            if not original_texts:
                errors.append("Missing original_text evidence.")
            elif not self._value_appears_in_original_text(
                field_name,
                value,
                original_texts,
            ):
                errors.append(
                    "Extracted value does not appear in original_text."
                )

            if not references:
                errors.append("No valid source references.")

        is_valid = not errors

        return {
            "value": value if is_valid else None,
            "source_references": references if is_valid else [],
            "is_valid": is_valid,
            "validation_errors": errors,
        }

    def validate(self, contact_info: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(contact_info, dict):
            raise ValueError("Contact information must be a dictionary.")

        validated = {}

        for field_name in ("email", "phone", "location"):
            print("contact info for field '{}': {}".format(field_name, contact_info.get(field_name)))
            validated[field_name] = self._validate_field(
                field_name,
                contact_info.get(field_name),
            )

        errors = []

        for field_name in self.mandatory_fields:
            field = validated.get(field_name)

            if field is None:
                errors.append(
                    "{}: mandatory field is missing.".format(field_name)
                )
            elif not field["is_valid"]:
                errors.append(
                    "{}: {}".format(
                        field_name,
                        "; ".join(field["validation_errors"]),
                    )
                )

        if errors:
            raise ContactValidationError(
                "Contact information validation failed: "
                + " | ".join(errors)
            )

        return {"education": validated}
