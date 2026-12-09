
import json
from typing import Any, Dict, List
from urllib.parse import urlparse


class ProfessionalLinksValidator:
    """Validates professional links JSON without Pydantic models."""

    @classmethod
    def validate(cls, links: List[Dict[str, Any]]) -> None:
        """
        Validate professional links JSON structure.

        Args:
            links: List of professional links to validate.

        Returns:
            Parsed and validated list of professional links.
        """

        if not isinstance(links, list):
            raise ValueError("Professional links must be a JSON array.")

        for index, link in enumerate(links):
            cls._validate_link(link, index)

        cls._validate_duplicates(links)

    @classmethod
    def _validate_link(
        cls,
        link: Dict[str, Any],
        index: int,
    ) -> None:

        if not isinstance(link, dict):
            raise ValueError(
                "Professional link at index {} must be an object.".format(index)
            )

        required_fields = {"platform", "url", "description"}

        if set(link.keys()) != required_fields:
            raise ValueError(
                "Professional link at index {} must contain exactly: {}.".format(
                    index, ", ".join(sorted(required_fields))
                )
            )

        for field_name in required_fields:
            cls._validate_extracted_field(
                link[field_name],
                field_name,
                index,
            )

        url = link["url"]["value"]

        if not url:
            raise ValueError(
                "Professional link at index {} has no URL.".format(index)
            )

    @staticmethod
    def _validate_extracted_field(
        field: Dict[str, Any],
        field_name: str,
        index: int,
    ) -> None:

        if not isinstance(field, dict):
            raise ValueError(
                "'{}' at index {} must be an object.".format(
                    field_name, index
                )
            )

        if set(field.keys()) != {"value", "source_references"}:
            raise ValueError(
                "'{}' at index {} must contain value and source_references.".format(
                    field_name, index
                )
            )

        value = field["value"]
        source_references = field["source_references"]

        if value is not None and not isinstance(value, str):
            raise ValueError(
                "'{}.value' at index {} must be a string or null.".format(
                    field_name, index
                )
            )

        if not isinstance(source_references, list):
            raise ValueError(
                "'{}.source_references' at index {} must be a list.".format(
                    field_name, index
                )
            )

        for reference in source_references:
            if not isinstance(reference, dict):
                raise ValueError(
                    "Source reference in '{}' at index {} must be an object.".format(
                        field_name, index
                    )
                )

            expected_reference_fields = {
                "document_id",
                "section",
                "subsection",
                "block_id",
                "paragraph_index",
                "table_index",
                "row_index",
                "column_index",
                "page_number",
                "original_text",
            }

            if set(reference.keys()) != expected_reference_fields:
                raise ValueError(
                    "Invalid source reference structure in '{}' at index {}.".format(
                        field_name, index
                    )
                )

    @staticmethod
    def _validate_duplicates(
        links: List[Dict[str, Any]],
    ) -> None:

        seen_urls = set()

        for link in links:
            url = link["url"]["value"].strip().rstrip("/").lower()

            if url in seen_urls:
                raise ValueError(
                    "Duplicate professional URL found: {}".format(url)
                )

            seen_urls.add(url)
