
from typing import Any, Dict, List


class SkillsValidator:
    """Validate and normalize extracted skills."""

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(data, dict):
            raise ValueError("Skills data must be a JSON object.")

        if set(data.keys()) != {"skills"}:
            raise ValueError(
                "Expected exactly one field: 'skills'."
            )

        skills = data["skills"]

        if not isinstance(skills, list):
            raise ValueError("'skills' must be a list.")

        validated_skills: List[str] = []
        seen = set()

        for index, skill in enumerate(skills):
            if not isinstance(skill, str):
                raise ValueError(
                    "Skill at index {} must be a string.".format(index)
                )

            skill = skill.strip()

            if not skill:
                raise ValueError(
                    "Skill at index {} must not be empty.".format(index)
                )

            # Deduplicate without treating capitalization as meaningful.
            normalized = skill.casefold()

            if normalized not in seen:
                seen.add(normalized)
                validated_skills.append(skill)

        data["skills"] = validated_skills
        return data
