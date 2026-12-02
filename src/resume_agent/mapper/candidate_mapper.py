
from typing import Any, Dict, List

from resume_agent.models.candidate import (
    CandidateProfile,
    Certification,
    Education,
    SourceReference,
    WorkExperience,
)
from resume_agent.models.document import ParsedDocument, TextBlock


class CandidateProfileMapper:
    """Validate extracted data and map it to CandidateProfile."""

    def map_to_candidate_profile(
        self,
        extracted_data: Dict[str, Any],
        document: ParsedDocument,
    ) -> CandidateProfile:
        """Build a CandidateProfile using verified source references."""

        blocks_by_id = self._build_block_index(document)

        work_experience = []
        for job in extracted_data.get("work_experience", []):
            items = []

            for item in job.get("experience_items", []):
                sources = self._resolve_sources(
                    item.get("source_block_ids", []),
                    blocks_by_id,
                    document.document_id,
                )

                # Derive original text from the real source blocks.
                original_text = "\n".join(
                    source.original_text for source in sources
                )

                

            work_experience.append(
                WorkExperience(
                    company=job.get("company"),
                    job_title=job["job_title"],
                    location=job.get("location"),
                    start_date_text=job.get("start_date_text"),
                    end_date_text=job.get("end_date_text"),
                    is_current=job.get("is_current"),
                    experience_items=items,
                )
            )

        education = []
        for item in extracted_data.get("education", []):
            sources = self._resolve_sources(
                item.get("source_block_ids", []),
                blocks_by_id,
                document.document_id,
            )

            education.append(
                Education(
                    institution=item["institution"],
                    degree=item.get("degree"),
                    field_of_study=item.get("field_of_study"),
                    graduation_date_text=item.get(
                        "graduation_date_text"
                    ),
                    sources=sources,
                )
            )

        certifications = []
        for item in extracted_data.get("certifications", []):
            sources = self._resolve_sources(
                item.get("source_block_ids", []),
                blocks_by_id,
                document.document_id,
            )

            certifications.append(
                Certification(
                    name=item["name"],
                    issuer=item.get("issuer"),
                    date_text=item.get("date_text"),
                    sources=sources,
                )
            )

        profile_data = {
            "full_name": extracted_data.get("full_name"),
            "contact": {
                "email": extracted_data.get("email"),
                "phone": extracted_data.get("phone"),
                "location": extracted_data.get("location"),
                "links": extracted_data.get("links", []),
            },
            "skills": extracted_data.get("skills", []),
            "work_experience": work_experience,
            "education": education,
            "certifications": certifications,
        }

        return CandidateProfile.model_validate(profile_data)

    @staticmethod
    def _build_block_index(
        document: ParsedDocument,
    ) -> Dict[str, TextBlock]:
        """Index source blocks and reject duplicate IDs."""

        blocks_by_id: Dict[str, TextBlock] = {}

        for block in document.blocks:
            if block.block_id in blocks_by_id:
                raise ValueError(
                    "Duplicate source block ID: "
                    f"{block.block_id}"
                )

            blocks_by_id[block.block_id] = block

        return blocks_by_id

    @staticmethod
    def _resolve_sources(
        block_ids: List[str],
        blocks_by_id: Dict[str, TextBlock],
        document_id: str,
    ) -> List[SourceReference]:
        """Resolve LLM-provided IDs into trusted source references."""

        if not block_ids:
            raise ValueError(
                "An extracted item has no supporting source block IDs."
            )

        sources = []
        seen_ids = set()

        for block_id in block_ids:
            if block_id in seen_ids:
                continue

            block = blocks_by_id.get(block_id)

            if block is None:
                raise ValueError(
                    f"Unknown source block ID: {block_id}"
                )

            sources.append(
                SourceReference(
                    document_id=document_id,
                    block_id=block.block_id,
                    page_number=block.page_number,
                    original_text=block.text,
                )
            )

            seen_ids.add(block_id)

        return sources
