# To do

## Next
- [ ] Run the interface on the Mac and confirm the tests pass with it.
- [ ] Collect real resumes that parse badly ("This is wrong" button) and label the correct result.
- [ ] Compare models on them (`gemma4:e4b`, `qwen3.8:27b-q4_K_M`).
- [ ] Calibrate the score (needs about 50 or more labelled resumes; there are 10).

## Bugs and risks
- [ ] An agreeing review adds 5 even to a capped section (50 becomes 55, 60 becomes 65). Caps should hold
      (`validator/review/scoring.py`).
- [ ] In the workflow the first model call gets 60 s including model loading; `load_timeout_seconds` is
      only used by the benchmark.

## Product
- [ ] Improvement advice per section.
- [ ] Job description matching.
- [ ] Ask about missing points and draft wording from the answers only.

## Gaps
- [ ] Suspicious OCR text is not reviewed; scanned resumes stay unverified.
- [ ] A review proposal cannot be accepted or applied.
- [ ] A split on the wrong line can pass the checks.
- [ ] A swallowed section is missed if it has a minor heading, or its section already exists.
- [ ] The parser does not say whether a heading matched exactly or fuzzily, so the score cannot
      use it (would need a parser change).

## Housekeeping
- [ ] Add `langgraph` and `streamlit` to `pyproject.toml` as optional dependencies.
- [ ] Recheck Python 3.9 (the parser and validator should not need LangGraph).
- [ ] Convert older relative imports to absolute ones.
- [ ] Add `.gitignore` (`.venv/`, `__pycache__/`, `*.egg-info/`, `out/`, `feedback/`).
- [ ] Update or retire `SESSION_CONTEXT.md`.

## Optional
- [ ] Rename the graph step `score` to `adjust_score`.
- [ ] Remove duplicate skills and languages in the parser, ignoring case.