# Architecture and roadmap

## Packages (`src/resume_agent/`)
| Package | Role | May import |
|---|---|---|
| `model/` | Pydantic data models | nothing else in the project |
| `parser/` | PDF to JSON | `model` |
| `llm/` | Model clients, reply checking, benchmark | only itself |
| `validator/` | Rules, grounding, scoring, review tasks (`review/`) | `model`, `llm` (never `parser`, except `cli.py`) |
| `workflow/` | LangGraph wiring and command line | all of the above |
| `ui/` | Streamlit interface; logic kept apart from screen code | `workflow`, `llm`, `model` |

## Flow
```
parse -> validate -> anything flagged? -- no --> report
                          |
                         yes -> review -> adjust scores -> report
```

## Decisions
- Deterministic first; the model is a fallback for parser mistakes.
- The model labels numbered lines and never writes content. Every answer is checked.
- Only the outcome of a review changes a score. The model's own certainty is never used.
- LangGraph is confined to `workflow/graph.py`.
- The Ollama client uses the standard library. Another server is a new `LlmClient` class
  registered with `register_provider`.

## Scores
- Section: 40% rules, 40% grounding, 20% how the section was identified.
- Caps: rule error 60; grounding below 90% 50; not verifiable 50.
- Resume: 60% weighted mean and 40% the weakest critical section, lowered when page text is
  left unassigned.
- After review: agrees +5 (up to 95); proposes a change -15; no usable answer: at most 50.

## Extending
- A rule: subclass `SectionRule` or `ResumeRule` and add it to the defaults.
- A review task: subclass `ReviewTask` and add it in `validator/review/factory.py`.

## Roadmap
| Phase | Content | State |
|---|---|---|
| 1 | Grounding and reference checks | done |
| 2 | More rules, confidence score | done |
| 3 | Automatic fixes | dropped: the parser already does nearly all of it |
| 4 | LLM clients, review tasks, LangGraph workflow | done |
| UI | Browser interface and collecting wrong parses | done |
| 5 | Model comparison and score calibration | next |
| 6 | Reporting and metrics | later |
| Later | Improvement advice, job matching, suggest-and-ask | planned |
