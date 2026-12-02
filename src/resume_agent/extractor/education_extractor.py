
from typing import Any, Dict, List


class EducationExtractor:
    """Extract education details from parsed resume blocks."""

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def extract(self, blocks: List[Any]) -> str:
        resume_text = self._build_resume_text(blocks)
        messages = self._build_prompt(resume_text)
        return self.llm.generate_json(messages)

    @staticmethod
    def _build_resume_text(blocks: List[Any]) -> str:
        parts = []

        for block in blocks:
            text = (
                block
                if isinstance(block, str)
                else getattr(block, "text", "")
            )

            if text and text.strip():
                parts.append(text.strip())

        return "\n\n".join(parts)

    @staticmethod
    def _build_prompt(
        resume_text: str,
    ) -> List[Dict[str, str]]:
        prompt_text = """
Extract the candidate's education details from the resume.

Return exactly one valid JSON object with this structure:
{
    "education": [
        {
            "institution": {
            "value": null,
            "original_text": null
            },
            "degree": {
            "value": null,
            "original_text": null
            },
            "field_of_study": {
            "value": null,
            "original_text": null
            },
            "start_date": {
            "value": null,
            "original_text": null
            },
            "end_date": {
            "value": null,
            "original_text": null
            },
            "grade": {
            "value": null,
            "original_text": null
            }
        }
    ]
}

Rules:
1. Return JSON only. Do not include Markdown fences.
2. The "education" field must always be an array.
3. Each education entry must contain exactly the specified fields.
4. For the "value" field use strings for known values and null for unknown values.
5. Extract only education explicitly supported by the resume.
6. Do not invent dates, degrees, institutions, or grades.
7. Preserve the original wording of degree and institution names.
8. Include universities, colleges, schools, and other relevant
   formal education entries.
9. Do not include work experience, certifications, skills, or projects.
10. Do not create an entry if the resume contains no education details.
11. If no education details are found, return an empty array.
12. Do not add fields outside the specified structure.
13. Preserve the original text from the resume for each field.

Resume:
""" + resume_text

        return [{"role": "user", "content": prompt_text}]
