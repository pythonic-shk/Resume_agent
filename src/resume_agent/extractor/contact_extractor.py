
from typing import Any, List


class ContactExtractor:
    """Extract contact information from parsed resume blocks."""

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def extract(self, blocks: List[Any]) -> str:
        resume_text = self._build_resume_text(blocks)
        prompt = self._build_prompt(resume_text)
        return self.llm.generate_json(prompt)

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
    def _build_prompt(resume_text: str) -> str:
        prompt_text = f"""
You are a contact information extraction component for a resume parser.

Extract the following contact fields from the supplied resume blocks:
- email
- phone
- location

Return ONLY valid JSON. Do not include Markdown or explanations.

Required JSON output schema:
{{
  "email": {{
    "value": null,
    "original_text": null
  }},
  "phone": {{
    "value": null,
    "original_text": null
  }},
  "location": {{
    "value": null,
    "original_text": null
  }}
}}

For every extracted field, follow this structure:

{{
  "value": "extracted value",
  "original_text": 
    "exact original text from the resume source block"
}}

Extraction rules:

1. Preserve the contact value as written in the resume. Do not invent,
   infer, or correct missing information.

2. Every non-null extracted value must have the orignal text from the document.

3. Copy original_text exactly from the source block's text. Do not
   paraphrase, summarize, or invent source text.

7. If a field is not present in the resume, return:
   {{
     "value": null,
     "original_text": null
   }}

8. Extract only email, phone, and location. Do not extract LinkedIn,
   GitHub, or other professional links.

9. Use only source blocks supplied in the input.

10. original_text must be copied exactly from the source block's text.


6. If you cannot identify a valid original_text for a non-null value,
   return value and original_text as None. Do not fabricate or invent original_text.

Resume:
{resume_text}
"""
        return [{"role": "user", "content": prompt_text}]
    