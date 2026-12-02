
# src/resume_agent/extractor/profile_extractor.py

from pydoc import text
from typing import Any, List


class ProfileExtractor:
    """Extract basic profile attributes from parsed resume blocks."""

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def extract(self, blocks: List[Any]) -> str:
        resume_text = self._build_resume_text(blocks)

        prompt = self._build_prompt(resume_text)

        # Assumes the abstract LLM interface exposes generate_json(prompt).
        # Change this call if your existing interface uses another method.
        return self.llm.generate_json(prompt)

    @staticmethod
    def _build_resume_text(blocks: List[Any]) -> str:
        text_parts = []

        for block in blocks:
            if isinstance(block, str):
                text = block
            else:
                text = getattr(block, "text", "")

            if text and text.strip():
                text_parts.append(text.strip())

        return "\n\n".join(text_parts)

    @staticmethod
    def _build_prompt(resume_text: str) -> str:
        prompt_text = """
        Extract only the candidate's basic profile attributes
        from the resume provided below.

        Your task is to extract the candidate's profile information from the supplied resume document blocks.

        Extract the following fields:

        full_name

        role

        original_summary

        For each field, return:

        value: the extracted value representing the field.

        original_text: the exact text from the original resume source block that supports the extracted value.

        Return a single valid JSON object with the following structure:

        {
        "profile": {
        "full_name": {
        "value": "extracted value or null",
        "original_text": "exact source text or null"
        },
        "role": {
        "value": "extracted value or null",
        "original_text": "exact source text or null"
        },
        "original_summary": {
        "value": "extracted value or null",
        "original_text": "exact source text or null"
        }
        }
        }

        For every extracted field, follow this structure:

            {
            "value": "extracted value",
            "original_text": 
                "exact original text from the resume source block"
            }

        Rules:
        1. Return JSON only. Do not include Markdown fences.
        2. Do not invent missing information. Use null when unknown.
        3. Preserve the candidate's original role and summary.
        4. Do not infer a summary if none is provided.
        5. Do not extract skills, contact information, links, employment history, education,
        certifications, or projects in this step.
        6. Use double quotes for JSON keys and string values.

        Resume:
        """ + resume_text
        return [{"role": "user", "content": prompt_text}]
