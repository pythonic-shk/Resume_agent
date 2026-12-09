import sys

from resume_agent.parser.pdf_parser import parse_pdf
from resume_agent.llm.factory import create_llm
from resume_agent.extractor.contact_extractor import ContactExtractor
from resume_agent.extractor.profile_extractor import ProfileExtractor
from resume_agent.extractor.work_experience_extractor import WorkExperienceExtractor
from resume_agent.validator.contact_validator import ContactValidator
from resume_agent.validator.profile_validator import ProfileValidator
from resume_agent.extractor.links_extractor import ProfessionalLinksExtractor
from resume_agent.validator.links_validator import ProfessionalLinksValidator
from resume_agent.extractor.skills_extractor import SkillsExtractor
from resume_agent.validator.skills_validator import SkillsValidator
from resume_agent.extractor.education_extractor import EducationExtractor
from resume_agent.validator.education_validator import EducationValidator
from resume_agent.validator.model_validator import ModelValidator
from resume_agent.builder.source_reference_builder import SourceReferenceBuilder
from resume_agent.mapper.work_experience_grouper import WorkExperienceGrouper
from resume_agent.mapper.experience_duration_calculator import (
    ExperienceDurationCalculator,
)
from resume_agent.extractor.test_extractor import TestExtractor
from resume_agent.models.candidate import (
    EducationList,
    Profile,
    WorkExperienceList, 
    Skills, 
    ContactInfo,
    ProfessionalLinkList,
)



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
        profile_with_references = source_reference_builder.build_profile_entity(profile_raw)
        profile_with_references = ModelValidator.validate(profile_with_references, Profile)
        contact_raw = contact_extractor.extract(blocks)
        contact_with_references = source_reference_builder.build_contact_entity(contact_raw)
        contact_with_references = ModelValidator.validate(contact_with_references, ContactInfo)
        education_raw = education_extractor.extract(blocks)
        education_with_references = source_reference_builder.build_education_entity(education_raw)
        education_with_references = ModelValidator.validate(education_with_references, EducationList)
        links_raw = links_extractor.extract(blocks)
        links_json = ModelValidator.validate(links_raw, ProfessionalLinkList)
        skills_raw = skills_extractor.extract(blocks)
        skills_json = ModelValidator.validate(skills_raw, Skills)
        work_experience_raw = work_experience_extractor.extract(blocks)
        work_extracted_data = ModelValidator.validate(work_experience_raw, WorkExperienceList)
        print(work_extracted_data.model_dump_json(indent=2))
        work_experiences = WorkExperienceGrouper.group(work_extracted_data)

        # 4. Calculate duration for each employment position.
        work_experiences = ExperienceDurationCalculator(
             llm=llm
        ).calculate(work_experiences)
        

        # 6. Validate each fragment.
        profile_validator = ProfileValidator()
        contact_validator = ContactValidator()
        links_validator = ProfessionalLinksValidator()
        skills_validator = SkillsValidator() 
        education_validator = EducationValidator()   
        profile_validator.validate(profile_with_references.model_dump())
        print("Profile validation passed.")
        contact_validator.validate(contact_with_references.model_dump())
        print("Contact validation passed.")
        education_validator.validate(education_with_references.model_dump())
        print("Education validation passed.")
        links_validator.validate(links_json.model_dump())
        print("Professional links validation passed.")
        skills_validator.validate(skills_json.model_dump())
        print("Skills validation passed.")
        for work_experience in work_experiences:
            print(work_experience.model_dump())
        print("Work experience validation passed.")
        education_validator.validate(education_with_references)

        # 7. Inspect the validated results.
        # print("Profile data:")
        # print(validated_profile)

        # print("\nContact data:")
        # print(validated_contact)

        # print("\nProfessional links:")
        # print(validated_links)

        # print("\nSkills:")
        # print(validated_skills_data)
        
        # print("\nEducation:")
        # print(validated_education_data)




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
