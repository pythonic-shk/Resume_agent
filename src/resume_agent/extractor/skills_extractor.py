
from typing import Any, Dict, List


class SkillsExtractor:
    """Extract skills from parsed resume blocks."""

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
Extract the candidate's skills from the resume.

Return exactly one valid JSON object with this structure:
{
    "skills": []
}

Rules:
1. Return JSON only. Do not include Markdown fences.
2. The "skills" field must always be an array of strings.
3. Extract technical skills, programming languages, frameworks,
   libraries, databases, cloud platforms, tools, methodologies,
   and clearly stated professional skills.
4. Include only skills supported by the resume.
5. Do not infer skills solely from job titles or responsibilities.
6. Preserve meaningful technology names and acronyms as written.
7. Remove duplicate skills, including obvious duplicates caused
   by differences in capitalization.
8. Do not include job titles, employer names, project descriptions,
   certifications, education details, or entire sentences.
9. Do not invent skills.
10. If no skills are found, return an empty array.
11. Do not add fields outside the specified structure.
12. Check for skills from keyss skills or technical skills sections, additionally also infer skills from the entire resume text, 
but do not infer skills solely from job titles or responsibilities.    

Resume:
""" + resume_text

        return [{"role": "user", "content": prompt_text}]
