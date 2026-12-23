"""Runs the broken resumes through a real model.

    python -m resume_agent.tests.validator.review.try_model [--model gemma4:e4b]
"""
import argparse

from resume_agent.llm import LlmSettings
from resume_agent.tests.validator.review.faults import catalog, merge_jobs, report_for, swallow_education
from resume_agent.validator.review import build_reviewer


def main() -> None:
    parser = argparse.ArgumentParser(description="Try the review tasks on a real model.")
    parser.add_argument("--model", default=LlmSettings().model)
    reviewer = build_reviewer(settings=LlmSettings(model=parser.parse_args().model), catalog=catalog())
    for fault in (merge_jobs, swallow_education):
        print(f"\n== {fault.__name__}")
        for result in reviewer.review(report_for(fault)).reviews:
            print(f"{result.task} ({result.section}, {result.location}): {result.outcome.value} {result.message}")
            for block in result.proposal:
                print(f"  -> {block.section}, dates {block.dates}, {len(block.lines)} lines")
                for line in block.lines[:2]:
                    print(f"       {line[:80]}")


if __name__ == "__main__":
    main()
