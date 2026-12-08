
from typing import Any, Dict, List
from resume_agent.models.candidate import ProfessionalLinkList


class ProfessionalLinksExtractor:
    """Extract professional links from resume blocks."""

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def extract(self, blocks: List[Any]) -> str:
        resume_text = self._build_resume_text(blocks)
        messages = self._build_prompt(resume_text)
        return self.llm.generate_json_with_thinking(messages, ProfessionalLinkList)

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

Your task is to identify and extract ALL professional links explicitly
present in the supplied resume.

The resume text may contain multiple blocks. Professional links,
platform names, URLs, and descriptions may be distributed across
different blocks or resume sections. You must analyze the complete
resume text to identify and extract all relevant professional links.

OBJECTIVE:

Extract every distinct professional profile, website, portfolio,
repository, blog, or other professional online resource explicitly
associated with the candidate.

EXTRACTION INSTRUCTIONS:

1. Analyze the entire resume before extracting professional links.
   Do not process each block independently.

2. Identify professional links appearing in sections such as:
   - Contact information
   - Personal information
   - Professional profiles
   - Social profiles
   - Portfolio
   - Projects
   - About or summary sections
   - Other relevant resume sections.

3. Extract links associated with professional platforms, including:
   - LinkedIn
   - GitHub
   - GitLab
   - Bitbucket
   - Stack Overflow
   - Kaggle
   - Medium
   - Personal websites
   - Professional portfolios
   - Technical blogs
   - Other professional platforms or online profiles.

4. Extract explicitly available URLs even when the platform name
   is not separately mentioned.

5. Identify the platform associated with each URL using the
   surrounding resume text and the URL itself when unambiguous.

6. A platform name and its corresponding URL may appear in different
   blocks. Associate them only when the relationship is clear.

7. A professional link may be displayed as:
   - A complete URL.
   - A shortened URL.
   - A hyperlink label with an associated URL in the source text.
   - A platform name followed by a username or profile URL.
   - A descriptive label followed by a URL.

8. Do not create multiple links from different textual representations
   of the same URL.

9. Extract all distinct professional links. Do not stop after finding
   the first link.

10. Do not extract email addresses or phone numbers as professional links.

FIELD EXTRACTION RULES:

11. platform.value:
    Extract the platform or website name associated with the URL.

    Examples:
    - LinkedIn
    - GitHub
    - GitLab
    - Personal Website
    - Portfolio
    - Medium

    Use the actual platform name when identifiable.
    Use "Personal Website" or "Portfolio" only when supported
    by the resume context.

12. url.value:
    Extract the actual URL explicitly available in the resume.

    Preserve the original URL whenever available.
    Do not construct, complete, correct, or guess missing URL components.
    Do not infer a URL from a username or platform name alone.

13. description.value:
    Extract the explicitly provided description or label associated
    with the professional link.

    Examples:
    - Personal Portfolio
    - GitHub Projects
    - Technical Blog
    - Professional Profile

    Do not generate descriptions based on assumptions about
    the platform or URL.

14. For EVERY extracted attribute (platform, url, description),
    populate both value and original_text.

15. original_text:
    Preserve the exact text from the original resume source block
    that supports the corresponding extracted value.

    Do not paraphrase, summarize, correct, or rewrite the original text.

16. The original_text for each attribute must contain only the
    source text supporting that particular attribute.

17. Do not copy the entire link entry into original_text when only
    a smaller portion of the source supports the extracted value.

18. When an attribute is explicitly unavailable or cannot be
    reliably identified, return null for its value and original_text.

19. Do not fabricate platform names, URLs, usernames, or descriptions.

DUPLICATE AND EXCLUSION RULES:

20. Avoid duplicate links. If the same URL appears multiple times,
    include it only once.

21. Treat URLs with minor textual differences as duplicates only
    when they clearly refer to the same destination.

22. Do not extract links from reference sections, bibliography sections,
    citations, or lists of third-party resources.

23. Do not extract URLs belonging to unrelated third-party websites
    merely because they appear in project descriptions or work
    experience statements.

24. Do not classify ordinary technology names, company names,
    or platform mentions as professional links when no corresponding
    profile, website, or URL is explicitly available.

25. Do not extract links from job descriptions, example URLs,
    documentation references, or instructional text included
    in the resume unless they explicitly represent the candidate's
    own professional profile or work.

MISSING INFORMATION:

26. A URL is the primary evidence for identifying a professional link.

27. If a platform is explicitly mentioned but no corresponding URL
    or identifiable profile link is available, do not create a
    professional link based only on the platform mention.

28. If a URL is available but its platform cannot be identified,
    retain the URL and set the unavailable platform to null.

29. If a description is unavailable, return null for both
    description.value and description.original_text.

30. If a professional link is available but some associated attributes
    are missing, retain the link with the available information.
    Do not discard an otherwise valid link.

31. If no professional links are explicitly present in the resume,
    return an empty links collection.

OUTPUT REQUIREMENTS:

32. Return exactly one JSON object matching the ProfessionalLinkList
    schema provided through structured output.

33. Do not add fields outside the supplied schema.

34. Every field represented by ExtractedField must contain:
    - value
    - original_text
    - source_references

35. Use an empty source_references array for every extracted field.
    Source references will be resolved separately by the application.

36. For unavailable ExtractedField values, return null for value
    and original_text, and an empty source_references array.

37. Ensure every extracted professional link conforms to the
    ProfessionalLink model.

38. Do not return explanations, comments, Markdown, or text outside
    the JSON object.

RESUME CONTENT:

""" + resume_text

        return [{"role": "user", "content": prompt_text}]
