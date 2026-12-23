# To do

## Next (phase 5)
- [ ] Collect real resumes that parse badly, and label the correct result.
- [ ] Compare models on them (`gemma4:e4b`, `qwen3.8:27b-q4_K_M`).
- [ ] Calibrate the score (needs about 50 or more labelled resumes; there are 10).

## Gaps
- [ ] Suspicious OCR text is not reviewed; scanned resumes stay unverified.
- [ ] A review proposal cannot be accepted or applied.
- [ ] A split on the wrong line can pass the checks.
- [ ] A swallowed section is missed if it has a minor heading, or its section already exists.
- [ ] The parser does not say whether a heading matched exactly or fuzzily, so the score cannot
      use it (would need a parser change).

## Housekeeping
- [ ] Add `langgraph` to `pyproject.toml` as an optional dependency.
- [ ] Recheck Python 3.9 (the parser and validator should not need LangGraph).
- [ ] Convert older relative imports to absolute ones.
- [ ] Add `.gitignore` (`.venv/`, `__pycache__/`, `*.egg-info/`, `out/`).
- [ ] Update or retire `SESSION_CONTEXT.md`.

## Optional
- [ ] Rename the graph step `score` to `adjust_score`.
- [ ] Remove duplicate skills and languages in the parser, ignoring case.
