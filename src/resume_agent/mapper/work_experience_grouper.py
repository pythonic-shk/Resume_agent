
from typing import Any, Dict, List, Optional, Tuple

from resume_agent.models.candidate import (
    ExtractedField,
    WorkExperience,
    WorkExperienceItem,
    WorkExperienceList,
)


class WorkExperienceGrouper:
    """Groups flat experience statements into employment positions."""

    GROUP_FIELDS = (
        "company",
        "job_title",
        "location",
        "start_date_text",
        "end_date_text",
        "is_current",
    )

    @classmethod
    def group(
        cls,
        extracted_data: WorkExperienceList,
    ) -> List[WorkExperience]:
        """
        Group flat WorkExperienceItem records into WorkExperience positions.

        Records without sufficient employment metadata are kept separate
        to avoid incorrectly combining different positions.
        """

        groups: Dict[Tuple[str, ...], Dict[str, Any]] = {}

        for index, record in enumerate(extracted_data.root):
            print("record:")
            print(record)
            print(":record")
            company_value = cls._get_value(record.company)
            job_title_value = cls._get_value(record.job_title)
            start_value = cls._get_value(record.start_date_text)
            end_value = cls._get_value(record.end_date_text)
            original_text = record.original_text
            item_type = record.item_type


            if company_value and job_title_value and start_value:
                group_key = (
                    cls._normalize(company_value),
                    cls._normalize(job_title_value),
                    cls._normalize(start_value),
                    cls._normalize(end_value),
                )
            else:
                # Insufficient metadata: do not guess which position
                # this statement belongs to.
                group_key = ("unresolved", str(index))

            if group_key not in groups:
                groups[group_key] = {
                    field: getattr(record, field)
                    for field in cls.GROUP_FIELDS
                }
                groups[group_key]["items"] = []

            group = groups[group_key]

            # Merge metadata and source references from subsequent records.
            for field in cls.GROUP_FIELDS:
                group[field] = cls._merge_fields(
                    group[field],
                    getattr(record, field),
                )

            # Preserve the original extracted item and its wording.
            group["items"].append(
                WorkExperienceItem(
                    original_text=original_text,
                    item_type=item_type,
                )
)

        work_experiences = []

        for group in groups.values():
            work_experiences.append(
                WorkExperience(
                    company=group["company"],
                    job_title=group["job_title"],
                    location=group["location"],
                    start_date_text=group["start_date_text"],
                    end_date_text=group["end_date_text"],
                    is_current=group["is_current"],
                    items=group["items"],
                )
            )

        return work_experiences

    @staticmethod
    def _get_value(field: Optional[ExtractedField]) -> Optional[str]:
        if field is None:
            return None

        return field.value

    @staticmethod
    def _normalize(value: Optional[str]) -> str:
        if not value:
            return ""

        return " ".join(value.casefold().split())

    @staticmethod
    def _merge_fields(
        existing: Optional[ExtractedField],
        incoming: Optional[ExtractedField],
    ) -> Optional[ExtractedField]:
        """Preserve the first available value and merge provenance."""

        if existing is None:
            return incoming

        if incoming is None:
            return existing

        existing_value = existing.value
        incoming_value = incoming.value

        # Keep the existing value when both are populated.
        # Grouping is based on normalized values, so these should
        # represent the same employment metadata.
        value = existing_value or incoming_value

        references = list(existing.source_references)
        seen = {
            reference.model_dump_json()
            for reference in references
        }

        for reference in incoming.source_references:
            reference_key = reference.model_dump_json()

            if reference_key not in seen:
                references.append(reference)
                seen.add(reference_key)

        return ExtractedField(
            value=value,
            source_references=references,
        )
