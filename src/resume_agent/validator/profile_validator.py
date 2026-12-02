from typing import Any, Dict


class ProfileValidator:

    REQUIRED_FIELDS = (
        "full_name",
        "role",
        "original_summary",
    )

    @staticmethod
    def validate(
        extracted_data: Dict[str, Any],
    ) -> Dict[str, Any]:

        if not isinstance(extracted_data, dict):
            raise ValueError(
                "Profile extraction must be a dictionary."
            )

        for field_name in ProfileValidator.REQUIRED_FIELDS:
            if field_name not in extracted_data:
                raise ValueError(
                    "Missing profile field: " + field_name
                )

            field_data = extracted_data[field_name]

            if not isinstance(field_data, dict):
                raise ValueError(
                    "Invalid structure for profile field: "
                    + field_name
                )

            if "value" not in field_data:
                raise ValueError(
                    "Missing value for profile field: "
                    + field_name
                )

            if "original_text" not in field_data:
                raise ValueError(
                    "Missing original_text for profile field: "
                    + field_name
                )

            if "source_references" not in field_data:
                raise ValueError(
                    "Missing source_references for profile field: "
                    + field_name
                )

        return {
            "profile": extracted_data
        }