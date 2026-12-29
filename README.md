# resume-agent

Turns a resume PDF into structured JSON, checks that JSON against the PDF, and asks a local
language model for a second opinion only when a check finds something suspicious.

```
PDF -> parser -> validator -> (model review, only when flagged) -> report with scores
```

## What it does
- **Parser:** deterministic, built on PyMuPDF. Handles multi-column layouts, tables and scans.
  Every section records where it came from (`source_reference`).
- **Validator:** checks each section against the PDF and a set of rules, then gives a status and a
  0-100 confidence score.
- **Review:** a model served by Ollama (default `gemma4:e4b`) looks at merged jobs and missed
  headings. It answers with line numbers, its answer is checked, and it never edits the parsed JSON.

## Quick start
After following [SETUP.md](SETUP.md):

```bash
python -m resume_agent.ui                        # in the browser
python -m resume_agent.main path/to/resume.pdf   # in the terminal
```

## Good to know
- The confidence score ranks results. It is not the probability that a parse is correct.
- Scanned resumes cannot be compared with a text layer, so they score at most 50 ("unverified").
- A model proposal is for a person to judge. It is not applied.

## Documents
| File | Contents |
|---|---|
| [SETUP.md](SETUP.md) | Installing and running |
| [PLAN.md](PLAN.md) | Architecture and roadmap |
| [PROGRESS.md](PROGRESS.md) | What is built |
| [TODO.md](TODO.md) | What is pending |
| [AGENTS.md](AGENTS.md) | Rules for coding assistants |
| ARCHITECTURE.md | Parser class map and SOLID notes |
| SESSION_CONTEXT.md | Handoff for a new assistant session: state, decisions, rules |
