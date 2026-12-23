# Progress (as of 23 December 2026)

## Done
- **Parser:** sections with source references, columns, tables, OCR for scans, contact links.
- **Validator:** grounding, reference, date, format, experience, title, leakage and completeness
  checks; section and resume scores.
- **LLM:** client interface, Ollama and fake clients, reply checking, benchmark.
- **Review:** merged-jobs and misplaced-heading tasks.
- **Workflow:** LangGraph pipeline, command line, `main.py`.

## Test status
Last full collection: 428 tests (282 parser, 146 validator, LLM and workflow), passing on
Python 3.11 in the development sandbox. After the `main.py` refactor the 12 workflow tests were
rerun. Python 3.9 has not been rechecked since phase 1.

The 10 samples: 9 text resumes are `valid` with confidence 100; the scanned `resume_1` is
`valid_with_warnings` at 50. A score of 100 means no check failed, not that the parse is proven.

## Model measurements (on the M5 Pro)
| Model | Speed | Benchmark task |
|---|---|---|
| `gemma4:e4b` | about 40 tokens/s | 11.9 s, correct 3 of 3 |
| `qwen3.8:27b-q8_0` | about 6 tokens/s | correct on the loading call, then 3 timeouts at 60 s |

`gemma4:e4b` also handled both broken copies of `two-column` (merged jobs, swallowed
education). One resume with two clean faults is not a measure of accuracy.
