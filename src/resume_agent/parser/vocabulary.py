"""Words the parser knows about. Edit this file to teach it new headings, titles and skills.

Nothing here is code: the Vocabulary class (config.py) compiles these into the patterns
the parser uses, so adding a keyword never means touching parsing logic.
"""

# Section headings: section name -> the headings that open it.
SECTIONS = {
    "coursework": ["coursework", "course work", "relevant coursework"],
    "learning": ["learning", "currently learning"],
    "responsibilities": ["positions of responsibility", "leadership roles", "volunteering"],
    "summary": ["summary", "professional summary", "career summary", "objective",
                "career objective", "profile summary", "about me", "about", "profile"],
    "contact": ["contact", "contact details", "contact information", "personal details",
                "personal information", "contact info", "personal info",
                "links", "social links", "online profiles", "profiles"],
    "skills": ["learning", "fields", "domain", "domains", "skills", "technical skills", "key skills", "core competencies",
               "skill set", "technologies", "tools", "technical expertise", "expertise", "areas of expertise", "tech",],
    "work_experience": ["experience", "experience summary", "summary of experience",
                        "work experience", "professional experience",
                        "employment", "employment history", "employment record", "work history",
                        "career history", "relevant experience", "professional background",
                        "work history internships", "experience internships", "internships",
                        "professional experience",],
    "research": ["research", "research experience",
                 "research and development"],
    "education": ["education", "academic background", "academics", "academic details",
                  "educational qualification", "educational qualifications", "graduate",
                    "undergraduate", "postgraduate", "qualifications", "academic qualifications", 
                    "qualification", "academic qualification", "academic details", "academic information",
                      "academic record", "academic history", "academic performance", "academic profile",],
    "certification": ["certifications", "certification", "certificates",
                      "licenses certifications", "courses", "training", "professional training",
                      "professional development", "trainings", "training and certifications",
                    "certifications and training", "certifications and courses", "courses and certifications",
                    "course", "courses",  "certification and courses", "certification and training",
                    "trainings and certifications", "certification and trainings", "certification and training"
                    ],
    "projects": ["projects", "key projects", "academic projects", "personal projects"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "patents", "awards and honors",
                     "awards and publications", "awards", "publications", "publications and patents",
                     "publications and presentations", "publications and awards"],
    "languages": ["languages"],
    "interests": ["area of interest", "interests", "interest", "hobbies", "hobbies and interests",
                  "interests and hobbies", "extracurricular activities", "extracurriculars",
                  "extracurricular activities and interests", "extra curricular activities",
                  "extra curriculars", "extra curricular", "extracurricular", "areas of interest",
                  "research interests", "research interest", "research and interests", "loves", "passions", "passion", "passionate about", "passion and interests",],
    "reference": ["references", "reference", "referees"],
}


# Sub-labels inside a skills section: they group skills and are not skills themselves.
SKILL_SUBLABELS = ("programming", "front-end development", "back-end development", "frameworks",
                   "database", "databases", "software", "libraries", "tools", "languages")

# Words that mark a job or degree title, grouped by field.
TITLE_GROUPS = {
    "general": "manager, director, officer, executive, coordinator, assistant, associate, analyst,"
               "consultant, specialist, lead, head, supervisor, president, founder, owner, ceo, cto,"
               "cfo, coo, intern, trainee, apprentice, administrator, representative, strategist, planner",
    "tech": "engineer, developer, programmer, architect, designer, scientist, tester, devops",
    "health": "nurse, doctor, physician, surgeon, pharmacist, therapist, dentist, technician,"
              "paramedic, radiographer",
    "law_finance": "advocate, lawyer, attorney, paralegal, counsel, accountant, auditor,"
                   "bookkeeper, banker, cashier, clerk, broker, underwriter",
    "education": "teacher, lecturer, professor, instructor, trainer, tutor, researcher, principal, dean",
    "media_sales": "editor, writer, journalist, photographer, marketer, recruiter, agent",
    "operations": "chef, cook, barista, bartender, waiter, driver, pilot, mechanic, electrician,"
                  "operator, receptionist, secretary, foreman",
}


# Skills and tools, grouped by field. Used to recognise a skills section by its content.
SKILL_GROUPS = {
    "tech": "python, java, javascript, typescript, sql, c++, c#, html, css, react, node, nodejs, aws,"
            "azure, gcp, docker, kubernetes, git, linux, jira, mongodb, postman, terraform,"
            "nodejs, node.js, expressjs, express.js, reactjs, react.js, angular, vue, django,"
            "flask, spring boot, php, mysql, postgresql, redis",
    "data_office": "excel, powerpoint, ms office, ms word, tableau, power bi, powerbi, sap, salesforce,"
                   "crm, erp",
    "design": "figma, photoshop, illustrator, indesign, sketch, premiere pro, after effects, canva",
    "engineering": "autocad, matlab, solidworks, solid works, ansys, catia, revit, staad pro, plc, scada",
    "finance": "tally, quickbooks, gaap, ifrs, bookkeeping, auditing, taxation, financial modeling",
    "marketing": "seo, sem, google analytics, google ads, hubspot, copywriting, content marketing",
    "health": "bls, acls, phlebotomy, patient care, triage, ehr, emr, infection control",
    "hr_general": "recruitment, payroll, onboarding, negotiation, leadership, communication,"
                  "project management, customer service, scrum, agile",
}


# Looser heading rules, tried in this order: (regex, section). "Project Experience" is
# projects and "Academic Achievements" is achievements, so order matters.
KEYWORD_PATTERNS = (
    ("certif|licen[sc]", "certification"),
    ("award|achiev|accomplish|honou?r|scholarship", "achievements"),
    ("project", "projects"),
    ("research", "research"),
    ("extra[\\s-]*curricular", "interests"),
    ("experience|employment|internship", "work_experience"),
    ("educat|academic|qualification", "education"),
    ("skill|competenc|proficienc|expertise", "skills"),
    ("referee|references?\\b", "reference"),
    ("interest|hobb", "interests"),
    ("languages?\\b", "languages"),
    ("summary|objective", "summary"),
)
