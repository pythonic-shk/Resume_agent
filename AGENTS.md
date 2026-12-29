# Instructions for coding assistants

Read `SESSION_CONTEXT.md` first, then `PLAN.md`, `PROGRESS.md` and `TODO.md`.

## Rules
1. Restate the plan and get agreement before writing code.
2. Keep the owner's edits, especially the keywords in `parser/vocabulary.py`.
3. Change the parser only when a bug needs it, and say so.
4. Prefer additive changes.
5. Use absolute imports (`from resume_agent...`) in every file you create or modify.
6. Follow OOP and SOLID, and the dependency table in `PLAN.md`.
7. Test against the 10 sample resumes in `tests/parser/resumes/`.
8. Run the tests and report honestly what passed, what failed and what was not run.

## Conventions
- Keep code Python 3.9 compatible: no `X | Y` type hints, no `match`.
- Data models are Pydantic v2 and live in `model/`.
- Tests use `FakeLlmClient`; they must not need a running model.
- Every test folder has an `__init__.py`.
- Never commit `feedback/`: it holds real resumes.

## Commands
```bash
pytest
python -m resume_agent.ui
python -m resume_agent.main resume.pdf
```
