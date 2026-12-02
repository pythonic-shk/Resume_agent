
from typing import Any, Dict, List


class ProfessionalLinksExtractor:
    """Extract professional links from resume blocks."""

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
Extract professional links explicitly present in this resume.

Return exactly one valid JSON object with this structure:
{
    "links": [{
        "platform": string or null,
        "url": string or null,
        "description": string or null
    }]
}

Rules:
1. Return JSON only. Do not include Markdown fences.
2. Extract links for LinkedIn, GitHub, GitLab, personal websites,
   portfolios, blogs, and other professional profiles.
3. Include only links supported by the resume.
4. Do not invent URLs or usernames.
5. Preserve the original URL whenever available.
6. Do not include email addresses or phone numbers as links.
7. Avoid duplicate links.
8. Each item in "links" must follow the ProfessionalLink model
   used by this application.
9. If no professional links are found, return an empty array.
10. Do not add fields outside the specified structure.
11. Do not extract links from the reference section.

Resume:
""" + resume_text

        return [{"role": "user", "content": prompt_text}]
