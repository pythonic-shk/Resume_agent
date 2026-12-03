
from typing import Any, Dict, List
from resume_agent.models.candidate import WorkExperienceList

class WorkExperienceExtractor:

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def extract(self, blocks: List[Any]) -> str:
        resume_text = self._build_resume_text(blocks)
        messages = self._build_prompt(resume_text)
        return self.llm.generate_json_with_thinking(messages, WorkExperienceList)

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
    You are an expert resume information extraction engine.

    Your task is to identify, extract, and organize ALL work experience
    entries from the supplied resume.

    The resume text may contain multiple blocks. Information belonging
    to a single employment position may be distributed across several
    blocks. You must analyze the complete resume text, identify related
    blocks, and group information belonging to the same employment
    position correctly.

    OBJECTIVE:

    Extract every distinct work experience position and its associated
    achievements, responsibilities, projects, and other relevant
    experience statements.

    Return exactly one valid JSON object matching the supplied
    WorkExperienceList schema.

    IMPORTANT GROUPING INSTRUCTIONS:

    1. Analyze the entire resume before extracting work experience.
    Do not process each block as an independent employment entry.

    2. Identify employment positions using available information such as:
    company name, job title, employment dates, location, and surrounding
    resume structure.

    3. A single employment position may span multiple consecutive blocks.
    Associate all relevant blocks with that position.

    4. Company name, job title, location, and employment dates may appear
    in different blocks. Combine these fields when they clearly refer
    to the same position.

    5. Do not create a new employment position merely because a new block
    begins.

    6. If the candidate held multiple positions at the same company,
    identify each position separately when the job titles or employment
    periods indicate distinct roles.

    7. If the candidate was promoted within the same company, create
    separate position entries for each distinct role.

    8. If a company has multiple roles, associate each achievement,
    responsibility, and project with the correct role based on its
    position in the resume and available contextual information.

    9. Do not associate an experience statement with a position when
    the relationship is unclear. Do not invent associations.

    10. Continue examining subsequent blocks until the next employment
        position or another clearly unrelated resume section begins.

    EXPERIENCE ITEM EXTRACTION:

    11. Extract each distinct achievement, responsibility, project,
        or other relevant experience statement as a separate record.

    12. Each record must contain the employment metadata associated
        with that experience statement:
        company, job_title, location, start_date_text, end_date_text,
        ,is_current, original_text and item_type.
 
    13. Repeat employment metadata across records belonging to the
        same position.

    14. Preserve the original wording of each experience statement.
        Do not summarize, paraphrase, improve, or rewrite it.

    15. Do not merge unrelated achievements, responsibilities, or
        projects into one original_text value.

    16. If a single bullet contains multiple closely related clauses
        describing one accomplishment, preserve the complete bullet
        as one experience statement.

    17. Extract meaningful role descriptions even when they are
        presented as paragraphs rather than bullet points.

    18. Do not extract standalone skills, education, certifications,
        personal details, or unrelated information as work experience.

    FIELD EXTRACTION RULES:

    19. company.value:
        Extract the company or organization name associated with
        the employment position.

    20. job_title.value:
        Extract the exact job title associated with the position.

    21. location.value:
        Extract the employment location when explicitly available.

    22. start_date_text.value:
        Preserve the original start date wording exactly as written.

    23. end_date_text.value:
        Preserve the original end date wording exactly as written.

    24. is_current.value:
        Return the string "true" when the resume explicitly indicates
        that the position is current, such as "Present" or "Current".
        Return the string "false" when the position is explicitly
        indicated as ended.
        Return null when the status cannot be determined.
        Do not infer current employment from the absence of an end date.

    25. original_text:
        Preserve the exact original experience statement from the resume.
        Do not include company names, job titles, dates, or locations
        unless they are part of the actual experience statement.

    26. item_type:
        Classify each experience statement using exactly one of:

        - "achievement":
        Measurable accomplishments, business outcomes, improvements,
        impact, successful delivery, or demonstrated results.

        - "responsibility":
        Ongoing duties, operational activities, ownership,
        leadership responsibilities, or regular job functions.

        - "project":
        Distinct projects, implementations, technical solutions,
        initiatives, or systems developed or delivered.

        - "other":
        Relevant work experience statements that do not clearly
        fit the other categories.

    27. Do not classify a statement as an achievement merely because
        it contains technical terminology.

    28. Do not invent metrics, outcomes, technologies, responsibilities,
        projects, or accomplishments.

    MISSING INFORMATION:

    29. For any unavailable optional field, return null.

    30. Do not fabricate company names, job titles, locations,
        dates, or employment status.

    31. If an experience statement is available but its company or
        employment position cannot be confidently identified, retain
        the experience statement with the available metadata set to null.
        Do not discard valid experience information.

    32. If no work experience is present, return an empty work_experience
        array.

    OUTPUT REQUIREMENTS:

    33. Return exactly one JSON object matching the WorkExperienceList
        schema provided through structured output.

    34. Do not add fields outside the supplied schema.

    35. Every field represented by ExtractedField must contain:
        - value
        - source_references

    36. Use an empty source_references array for every extracted field.
        Source references will be resolved separately by the application.

    37. For unavailable ExtractedField values, return null for value
        and an empty source_references array.

    38. Ensure every work experience record has a valid item_type.

    39. Do not return explanations, comments, Markdown, or text outside
        the JSON object.

    Resume:
    """ + resume_text

        return [
            {
                "role": "user",
                "content": prompt_text,
            }
        ]