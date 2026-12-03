import sys

from resume_agent.parser.pdf_parser import parse_pdf
from resume_agent.llm.factory import create_llm
from resume_agent.extractor.contact_extractor import ContactExtractor
from resume_agent.extractor.profile_extractor import ProfileExtractor
from resume_agent.extractor.work_experience_extractor import WorkExperienceExtractor
from resume_agent.validator.contact_validator import ContactValidator
from resume_agent.validator.profile_validator import ProfileValidator
from resume_agent.validator.json_validator import JsonValidator
from resume_agent.extractor.links_extractor import ProfessionalLinksExtractor
from resume_agent.validator.links_validator import ProfessionalLinksValidator
from resume_agent.extractor.skills_extractor import SkillsExtractor
from resume_agent.validator.skills_validator import SkillsValidator
from resume_agent.extractor.education_extractor import EducationExtractor
from resume_agent.validator.education_validator import EducationValidator
from resume_agent.builder.source_reference_builder import SourceReferenceBuilder
from resume_agent.mapper.work_experience_grouper import WorkExperienceGrouper
from resume_agent.mapper.experience_duration_calculator import (
    ExperienceDurationCalculator,
)
from resume_agent.models.candidate import WorkExperienceList



def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python -m resume_agent.main <file.pdf>")
        raise SystemExit(2)

    file_path = sys.argv[1]

    try:
        document = parse_pdf(file_path)
        print(f"\nDocument: {document.source_filename}")
        print(f"Pages: {document.page_count}")
        print(f"Extraction : {document}\n")

        source_reference_builder = SourceReferenceBuilder(document)
        llm = create_llm()
        blocks = document.blocks
        profile_extractor = ProfileExtractor(llm)
        contact_extractor = ContactExtractor(llm)
        links_extractor = ProfessionalLinksExtractor(llm)
        skills_extractor = SkillsExtractor(llm)
        education_extractor = EducationExtractor(llm)
        work_experience_extractor = WorkExperienceExtractor(llm)

        # 4. Extract independent JSON fragments.
        profile_raw = profile_extractor.extract(blocks)
        print(profile_raw)
        profile_with_references = source_reference_builder.build_profile_entity(profile_raw)
        print("profile_with_references:")
        print(profile_with_references)
        contact_raw = contact_extractor.extract(blocks)
        print(contact_raw)
        contact_with_references = source_reference_builder.build_contact_entity(contact_raw)
        print("contact_with_references:")
        print(contact_with_references)
        print(":contact_with_references")
        education_raw = education_extractor.extract(blocks)
        print(education_raw)
        education_with_references = source_reference_builder.build_education_entity(education_raw)
        print("education_with_references:")
        print(education_with_references)
        print(":education_with_references")
        links_raw = links_extractor.extract(blocks)
        skills_raw = skills_extractor.extract(blocks)
        work_experience_raw = work_experience_extractor.extract(blocks)
        print("work_experience_raw:")
        print(work_experience_raw)
        work_extracted_data = WorkExperienceList.model_validate_json(work_experience_raw)
        work_experiences = WorkExperienceGrouper.group(work_extracted_data)

        # 4. Calculate duration for each employment position.
        work_experiences = ExperienceDurationCalculator(
            llm=llm
        ).calculate(work_experiences)

        print("work_experiences:")
        print(work_experiences)
        

        # 5. Parse the JSON responses.
        json_validator = JsonValidator()

        profile_data = json_validator.parse(profile_with_references)
        print('profile_data', profile_data)
        contact_data = json_validator.parse(contact_with_references)
        links_data = json_validator.parse(links_raw)
        skills_data = json_validator.parse(skills_raw)
        education_data = json_validator.parse(education_with_references)

        # 6. Validate each fragment.
        profile_validator = ProfileValidator()
        contact_validator = ContactValidator()
        links_validator = ProfessionalLinksValidator()
        skills_validator = SkillsValidator() 
        education_validator = EducationValidator()   

        validated_profile = profile_validator.validate(profile_data)
        validated_contact = contact_validator.validate(contact_data)
        validated_links = links_validator.validate(links_data)
        validated_skills_data = skills_validator.validate(skills_data)
        validated_education_data = education_validator.validate(education_data)

        # 7. Inspect the validated results.
        print("Profile data:")
        print(validated_profile)

        print("\nContact data:")
        print(validated_contact)

        print("\nProfessional links:")
        print(validated_links)

        print("\nSkills:")
        print(validated_skills_data)
        
        print("\nEducation:")
        print(validated_education_data)




        # mapper = CandidateProfileMapper()

        # profile = mapper.map_to_candidate_profile(
        #     extracted_data=extracted_data,
        #     document=document,
        # )

        # print(profile.model_dump_json(indent=2))


    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
