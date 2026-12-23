"""Deliberately broken parses of the sample resumes, as (raw JSON, report)."""
from resume_agent.parser.config import Vocabulary
from resume_agent.tests.validator.helpers import parsed, pdf, with_data
from resume_agent.validator.factory import build_validator
from resume_agent.validator.review.headings import HeadingCatalog

CASE = "two-column"


def catalog():
    return HeadingCatalog(Vocabulary().sections)  # your own heading keywords


def merge_jobs(data):
    jobs = data["work_experience"]
    first, second = jobs[0], jobs.pop(1)
    first["lines"] += second["lines"]
    first["source_reference"] += second["source_reference"]


def swallow_education(data):
    """Education lost into the last job, with its heading as an ordinary line."""
    education = data.pop("education")
    job = data["work_experience"][-1]
    job["lines"].append("Education")
    for entry in education:
        job["lines"] += entry["lines"]
        job["source_reference"] += entry["source_reference"]


def report_for(fault=None, case=CASE):
    raw = with_data(case, fault) if fault else parsed(case)
    return build_validator().validate(raw, pdf(case))
