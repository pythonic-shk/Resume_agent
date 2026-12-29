# Setup

All commands run from the workspace root (the folder with `pyproject.toml`).

## Requirements
- Python 3.11 and [uv](https://docs.astral.sh/uv/) (macOS on Apple Silicon is the main target).
- Tesseract with English language data, for scanned resumes: `brew install tesseract`.
- [Ollama](https://ollama.com), only for the model review.

## Install
```bash
uv venv --python 3.11
source .venv/bin/activate
uv pip install -e ".[test]"
uv pip install langgraph        # the workflow, main.py and the interface need it
uv pip install streamlit        # the interface
```

## Model
```bash
ollama pull gemma4:e4b          # the default model
```
Start the Ollama app or run `ollama serve`. Clean resumes are never sent to the model.

## Run
```bash
python -m resume_agent.ui                                   # browser, this machine only
python -m resume_agent.main resume.pdf                      # parsed JSON and report
python -m resume_agent.workflow.cli resume.pdf [--json] [--model NAME]
python -m resume_agent.validator.cli resume.pdf [--json]    # no model, no LangGraph
python -m resume_agent.parser.cli resume.pdf                # parsed JSON only
```
Without the editable install, put `PYTHONPATH=src` in front.

Exit codes of the validator and workflow commands: 0 valid; 1 warnings or needs review;
2 rejected or bad input.

## Test
```bash
pytest                                        # everything, a few minutes
pytest src/resume_agent/tests/workflow        # one area: parser, validator, llm, workflow, ui
pytest -k two-column                          # one sample resume
```

## Try the model
```bash
python -m resume_agent.llm.benchmark --model gemma4:e4b                  # speed and a simple task
python -m resume_agent.tests.validator.review.try_model --model gemma4:e4b   # broken resumes
```

## Personal data
The interface saves flagged resumes in `feedback/`. Add it to `.gitignore`.

## Troubleshooting
- `ImportError: attempted relative import...`: a test folder is missing its `__init__.py`.
- `LangGraph is not installed`: `uv pip install langgraph`.
- `failed unavailable` in the review: Ollama is not running, or the model is not pulled.
