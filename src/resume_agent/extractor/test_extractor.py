
from typing import Any, Dict, List
from resume_agent.models.candidate import TestCompanyList

class TestExtractor:

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def extract(self, blocks: List[Any]) -> str:
        resume_text = self._build_resume_text(blocks)
        messages = self._build_prompt(resume_text)
        return self.llm.generate_json(messages, schema=TestCompanyList.model_json_schema())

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
    Extract employment metadata from the following resume headings.

For each heading:
1. Extract the job title.
2. Extract the company name.
3. Extract the location.
4. Extract the start and end dates.

IMPORTANT:
- The company name and location may appear in the same segment.
- For the format "Company, Location", extract the company before the
  location and the location after it.
- Do not leave company null when a company name is explicitly present.
- Do not confuse the company name with the location.

Headings:

Lead Data and AI Engineer | Oracle, Bengaluru | Jun 2021 - Apr 2026
Senior Data Engineer | CAST Software, Bengaluru | Oct 2018 - Jun 2021
Data Engineer | Accenture, Bengaluru | Oct 2016 - Oct 2018
    """ + resume_text

        return [
            {
                "role": "user",
                "content": prompt_text,
            }
        ]