# Session context: resume parser, validator and LLM review (updated 23 December 2026)

Use this at the start of a new chat: attach a zip of the **current** project folder (without `.venv`) and
paste the starter message.

---

## 0. Starter message (paste this first)

> I'm continuing a project from an earlier chat. The attached zip is the current code; read
> `SESSION_CONTEXT.md` inside it first. Rules: keep my edits (my keywords are in `parser/vocabulary.py`),
> change the parser only when a bug needs it and tell me when you do, make additive changes, use absolute
> imports in every file you create or modify, test on my 10 sample resumes, run the tests and report
> honestly what passes and fails, and use OOP/SOLID. No code before you have restated the plan.
>
> What I want to do now: **<describe it, and paste any error output here>**

---

## 1. State at a glance

| Part | State |
|---|---|
| Parser (PyMuPDF, deterministic) | done |
| Validator phase 1 (grounding, references) and phase 2 (more rules, confidence score) | done |
| Phase 3 (auto-fixes) | **dropped**: the parser already cleans spacing, punctuation and contact duplicates |
| Phase 4a (LLM clients, benchmark), 4b (review tasks), 4c (LangGraph workflow, `main.py`) | done |
| Browser interface (`ui/`, Streamlit) with a "This is wrong" button | done, not yet run on the owner's Mac |
| Phase 5 (model comparison, score calibration) | **next**, needs saved bad parses |
| Phase 6 (reporting, metrics) | later |
| Resume improvement advice, job description matching, suggest-and-ask | later (see End goal) |

Model locked for now: **`gemma4:e4b`** (must stay easy to extend). `qwen3.8` is the comparison.

**The owner's copy may differ from any zip made in a chat.** Updates were copied in by hand and several
times a file was missing or stale. Trust the attached code, and check it before assuming.
Reported by the owner: `pytest` and `python -m resume_agent.main cv1.pdf` ran without errors on their Mac
after 4c and the `main.py` refactor. **Unconfirmed there:** the interface.

### End goal
Parse and validate with a confidence score; evaluate the resume and suggest improvements; compare it with
a job description; ask the user about missing points and suggest wording; all in a user interface.
**The app must never add experience the user does not have:** a missing requirement becomes a question.

### Suggested next steps
1. Run the interface on real resumes and save the bad parses with the button.
2. Label them, compare models, calibrate the score (phase 5).
3. Improvement advice (rules first, then the model), then job description matching, then
   suggest-and-ask, each as a tab in the interface. Test early whether `gemma4:e4b` is good enough.

## 2. Environment

- macOS on Apple Silicon (M5 Pro). Workspace root: `/Users/shkmac/resume_agent`.
- Python 3.11 managed with `uv`, venv `.venv` (prompt shows `(resume-agent)`).
- Also tested here on Python 3.9 with PyMuPDF 1.26.5 (the user's reported versions); Tesseract 5.5.5,
  pytesseract 0.3.13. Code must stay Python 3.9 compatible: no `X | Y` type hints, no `match`.
- Pydantic v2 (>= 2.5). Models will be served with **Ollama**; the design must stay hardware independent.
- The user's `pyproject.toml` has no `[build-system]`; pip falls back to setuptools. `pip install -e .`
  makes `resume_agent` importable; `*.egg-info` is a harmless build leftover (add to `.gitignore`).

## 3. Layout

```
resume_agent/                 <- workspace root, run pytest here
  README.md SETUP.md PLAN.md PROGRESS.md TODO.md AGENTS.md CLAUDE.md ARCHITECTURE.md
  src/resume_agent/
    main.py                   runs the workflow; prints parsed JSON and summary
    model/                    Pydantic only (validation.py also holds scores and review results)
    parser/                   PDF -> JSON (section 5)
    llm/                      LlmClient, OllamaClient (stdlib), FakeLlmClient, reply parsing, factory, benchmark
    validator/                rules/, grounding, confidence.py, dates.py, pipeline, cli.py
      review/                 MisplacedHeadingTask, MergedJobsTask, Reviewer, ReviewScorer (scoring.py)
    workflow/                 steps.py, graph.py (only LangGraph import), factory.py, cli.py
    ui/                       service.py, feedback.py, presenter.py (no Streamlit); view.py, app.py, __main__.py
    tests/                    parser/ (+ resumes, expected), validator/ (+ review/), llm/, workflow/, ui/
```

Imports: `parser -> model`; `llm` imports only itself; `validator -> model, llm` and never the parser
(except `cli.py`); `workflow` wires everything; `ui -> workflow` and nothing imports `ui`. `llm` is a sibling of `validator` by the owner's choice.

## 4. Running things (from the workspace root)

```bash
uv pip install -e ".[test]" && uv pip install langgraph streamlit
pytest
python -m resume_agent.ui                     # the browser interface, localhost only
python -m resume_agent.main resume.pdf
python -m resume_agent.workflow.cli resume.pdf [--model NAME] [--json]
python -m resume_agent.validator.cli resume.pdf [--json]
python -m resume_agent.llm.benchmark --model gemma4:e4b
python -m resume_agent.tests.validator.review.try_model --model gemma4:e4b
```

## 5. Parser: how it works

`build_parser(settings=None, vocab=None, clock=None) -> ResumeParser` (`parser/factory.py`, the composition root).
`ResumeParser.parse(path, debug=None, heading_log=None) -> RawResume`; `raw.data` is the JSON, `raw.evaluation` the
schema check, `raw.resume()` the typed `Resume`.

Pipeline: words (`words.py`) -> OCR if scanned (`ocr.py`: first pass, then each column re-read separately,
header zoomed for contact details) -> segments (`segments.py`) -> ruled tables (`tables.py`) -> column
detection and reading order (`reading_order.py`, `page_layout.py`) -> sections by headings (`sectionizer.py`,
`headings.py`) -> clean-up steps (`post_processing.py`) -> entries (`entries.py`, `dates.py`) -> contact
(`contact.py`) -> profile (`profile.py`) -> models (`section_builders.py`) -> `Resume`.

Rules worth remembering:
- **Vocabulary is data**: section headings, title words and skills live in `parser/vocabulary.py`
  (the user's keywords, unchanged). `"publications"` is under `achievements`, as the user chose;
  `"research"`-headed dated positions become a separate `research` section.
- Heading detection order: exact alias -> compound split ("Awards / Scholarships") -> keyword rules ->
  fuzzy match; plus layout clues (size, bold, caps, ruled line, shaded bar, spacing, margin column).
  Unknown headings are kept as `other: <heading>`, refiled by content when clear, and reported in `warnings`.
- **Total experience**: months from dated work entries only, overlaps merged, gaps not counted, year-only
  ranges = whole years, "present" = the injected `Clock` date. A newest job with only a start date counts
  as one month, and `months_if_latest_ongoing` reports the other figure. `approximate: true` flags it.
- `source_reference`: block ids are `block_no` / `line_no` of `page.get_text("words")`. On scans, block ids
  come from OCR (column text: 1000/2000+, zoomed header: 9000+), so only `bbox` is reliable there.
- Contact details come from the header only, not from body sections. Hidden hyperlinks are used, and
  (since the last change) **the contact `source_reference` also cites where each hyperlink sits on the page**
  (`ContactDetails.link_boxes`).
- OCR clean-ups: handle repair when a profile URL is almost the candidate's name (`kama-radharamanan` ->
  `kamal-radharamanan`).

## 6. Output JSON shape

```
profile  {name, title, total_experience{months, years, text, approximate, [months_if_latest_ongoing]}, details[], source_reference[]}
contact  {emails[], phones[], links[], [address], [other[]], source_reference[]}
<list section> {items[], source_reference[]}       summary, links, skills, languages, interests, learning, certification,
                                                    projects, achievements, responsibilities, reference, coursework
<entry section> [ {dates, lines[], [type="highlights"], [title], [company], source_reference[]} ]   work_experience, education, research
"other: <heading>" {items[], source_reference[]}
warnings []
```
Sections that are not in the PDF are left out. Optional keys are omitted when empty.

## 7. Validator

### Decisions already made
- **Deterministic first, LLM as fallback.** Per-section validation; each result is a typed `ValidatedSection[T]`
  (value untouched, status, issues, grounding). The LLM only labels/suggests, never silently rewrites.
- **The LLM labels, it does not write**: it answers with decisions over numbered source lines (which lines form a
  job, which section a line belongs to), so it cannot invent content. Every LLM answer is verified deterministically.
- Escalate to the LLM only **parser errors** (merged jobs, a heading read as a section) and suspicious OCR text.
  Document ambiguity (a job with no end date) and document errors are flagged, never guessed by the LLM.
- Models (open weights, served by Ollama): primary **Gemma 4 26B MoE** (`gemma4:26b`, about 3.8B active
  parameters), compare **Qwen3.8-27B** (`qwen3.8:27b`). Both are unbenchmarked for this task: run a bake-off on the
  golden set + fault injection (verdict accuracy, text not in the PDF, valid-JSON rate, slowest 5% latency).
  Verify the Ollama tags with `ollama pull`. Use only the official Qwen repo on Hugging Face (many personal copies exist).
- Workflow engine: **LangChain / LangGraph** (optional extra), confined to the graph builder and the LLM client
  adapter. Everything else is plain classes testable without it. Hardware independent: model name, server URL,
  timeouts, `keep_alive`, output cap are settings; one adapter knows Ollama, another could point at any
  OpenAI-compatible server (vLLM later).
- **Latency**: under 60 seconds per LLM call. Prompt about 2k tokens, output 200 to 400 tokens, thinking off,
  temperature 0, schema-constrained JSON, hard timeout 60 s (soft 30 s), model kept loaded (cold start can exceed a
  minute), one request at a time, cap on calls per resume. A timeout gives `needs_review`, never `valid`.
  (A reported Ollama issue: `gemma4:26b` may not stop on concurrent requests, so cap output and treat a truncated
  answer as a failed call.) First step in the LLM phase: benchmark first-token time and tokens/second on the machine.
- Output must serve **either a rule-based or an LLM consumer** (undecided): one `ValidationReport` plus presenters
  (machine view with statuses/codes/numbers; a short plain-language note generated from the issues).

### Confidence score (built)
Section: `100 * (0.40*rules + 0.40*grounding + 0.20*provenance)`; rule error weight 3, warning 1. Caps:
rule error 60, grounding below 0.9 50, not verifiable 50 (grounding left out of the formula). Provenance
is only 1.0, 0.6 (filed from an unrecognised heading) or 0.4 (`other:`), since the parser does not report
match type. Resume: 0.6 weighted mean + 0.4 weakest critical section, scaled down below 90% page coverage.
After review: unchanged +5 (up to 95), proposal -15, rejected or no answer capped at 50. The model's own
confidence is never used.

### LLM review (built)
- Flags: a work entry with two or more date ranges; a heading-like line naming a major section that is
  missing from the resume. Clean text resumes make no calls.
- The model returns line numbers only. Checks: all lines once and in order, one date range per job,
  allowed section names. Results are proposals in `report.reviews`; parsed JSON is never changed.
- Headings are reviewed first; a proposal there stops a merged-jobs proposal for the same section.
- Graph: parse -> validate -> (review -> score, only if flagged). Max 4 calls per resume.
- Where this differs from the decisions above: model is `gemma4:e4b`, Ollama client is standard library
  (no LangChain), no auto-fix step, suspicious OCR text is not sent to the model.

### Interface (built)
`python -m resume_agent.ui`: upload a PDF; status, confidence, per-section score, grounding, issues, model
proposals, parsed JSON download. "This is wrong" saves PDF, parsed JSON, report and notes to
`feedback/<hash>/` (override with `RESUME_AGENT_FEEDBACK_DIR`). That folder holds personal data: keep it out
of git. Proposals can be read but not accepted.

### Measurements on the owner's M5 Pro (100% GPU)
`gemma4:e4b`: about 40 tok/s, 11.9 s, correct 3/3. `qwen3.8:27b-q8_0`: about 6 tok/s, timed out at 60 s.
`qwen3.8:27b-q4_K_M` not yet measured. `gemma4:e4b` handled both broken `two-column` cases.

### Built in phase 1
`validator/` classes: `ValidatorSettings` (config), `TextNormalizer`, `SourceTextProvider` (+ `PdfSourceTextProvider`),
`GroundingChecker` (+ `GroundingPool/Unit`), `SectionAdapter` family + `AdapterRegistry` (profile, contact, list,
entries), `SectionRule` base + `ReferencePresentRule`, `ReferenceOnPageRule`, `ReferenceIdsRule`, `GroundingRule`,
`SectionValidator`, `StatusPolicy`, `ResumeValidator`, `build_validator()`, CLI.

**Grounding rule (deterministic, no LLM):** take the PDF words whose centre is inside each cited bbox (plus hidden
link addresses under it); split every output piece into words with one normaliser (NFKC, casefold, letters and digits
only); match as a **multiset** (each PDF word grounds one output word); unit ratio = matched/words; section ratio =
all matched / all words. Levels: >= 0.98 grounded, >= 0.85 minor (warning), else ungrounded (error). `utilisation`
(share of the cited text used) is informational. `total_experience` is not grounded (computed; a later rule recomputes
it). The title is grounded against the profile references plus the work entries' references. Scans have no text layer:
**not verifiable**, no percentage, severity from `unverifiable_severity` (default WARNING, so a scan is never plain
"valid"). Reported versions: `grounding_version = "1"`.

Issue codes: `SCHEMA_INVALID`, `REF_MISSING`, `REF_PAGE_INVALID`, `REF_BBOX_OUT_OF_PAGE`, `REF_ID_NOT_FOUND` (warning),
`GROUND_UNGROUNDED` (error), `GROUND_MINOR` (warning), `GROUND_NOT_VERIFIABLE`.
Statuses: `valid`, `valid_with_warnings`, `needs_review` (any error in a section), `rejected` (JSON fails the schema).

## 8. Test status and what is left

Last full run in the sandbox (23 December 2026): **434 passed** (282 parser; 152 validator, LLM, workflow and
interface) on Python 3.11, Streamlit 1.69.0, LangGraph 1.3.6, with the fake model. Python 3.9 not rechecked
since phase 1.

Samples (`tests/parser/resumes/`): 9 text resumes are `valid`, confidence 100; scanned `resume_1` is
`valid_with_warnings`, 50, unverified.

**To do**
- Collect resumes that parse badly, label them, compare models, calibrate the score (needs about 50).
- Review suspicious OCR text; let a proposal be accepted.
- Known gaps: a split on the wrong line can pass the checks; a swallowed section with a minor heading, or
  whose section already exists, is missed.
- Project skill `.claude/skills/session-handoff/SKILL.md` keeps these documents current.
- Housekeeping: add `langgraph` and `streamlit` to `pyproject.toml`, `feedback/` to `.gitignore`, convert older relative imports.

## 9. Working agreements

- Keep the user's edits (especially `parser/vocabulary.py`). If a file was edited since the zip, diff before replacing.
- Be honest about what was and was not tested; say when something could not be reproduced.
- Additive changes; the validator must not break the parser. Any parser change is stated, justified, and proven with
  a before/after comparison of the JSON on all 10 resumes.
- Tests first for each rule: unit tests with a fake PDF, a golden check on the sample resumes, and fault injection.
- Every test folder needs an `__init__.py`.
- Long commands hit a 300-second limit in the assistant's sandbox: run the test suites in parts.
- Do not run `pkill -f pytest` in a shell command that itself contains "pytest" (it kills the shell).

## 10. Known points to look at

### 1 January 2027 (fifth round)
- Owner's rules: every link goes to `contact`, there is no "Links" section (vocabulary changed; reverses the
  earlier rule); "Fields"/"Domain" are skills; unclaimed text goes to `unnamed`.
- `places.py` now confirms header lines with `pycountry` and `geonamescache` (new dependencies in
  pyproject; `uv.lock` not regenerated).
- Validator: `rules/anomalies.py` (section content, dates, entries) and `rules/integrity.py` (file-level:
  hidden text, odd characters, template text, overlap, clipping, OCR confidence). Caps in `issue_caps`,
  starting values. The reviewer sends nothing to a model when hidden text is found.
- Not done: OCR-against-native box comparison, non-dictionary word ratio, watermark images.


### 30 December 2026 (fourth round)
- Owner's rules: locations in the header go to `contact.address` (`resume_agent/places.py`); links are output
  as the address they open, not the printed text (`parser/link_targets.py`); "Research Interests" is
  interests (only "Research" / "Research Experience" are research); "Learning" is skills.
- Validator: address, link or schooling in profile; link label instead of address; ambiguous
  research/interests sections. Each caps the section at 75. The place list is not exhaustive.
- Expected files changed: cv1, resume_1, two-column, vivid-single, Andrew; the reference-text test accepts
  hyperlink targets; resume_with_tables now expects the education-in-profile warning.


### 29 December 2026 (third round)
- Owner's rules: template addresses (example.com, youremail, name@, name.) are flagged; web links leave
  `contact` when the resume has its own "Links" section; education entries keep everything under `lines`
  (no title/company); teaching experience counts in total experience.
- Validator: skills in profile, proficiency listed as a language, merged education entries, sections cut
  short (`CutSectionRule`). New LLM task `misfiled_lines` for flagged profiles (fake model only so far);
  an "unchanged" answer no longer raises a score capped by a check.
- Expected files changed: two-column, vivid-single (contact links); their validator tests expect the
  placeholder warning.
- Open: Ankan's skill chips are flagged but not moved; LLM tasks for the other issue codes.


### 29 December 2026 (second round of feedback)
- Owner's decision: every research heading -> `research` (with or without dates); extracurricular headings ->
  `interests` only. `ResearchRelabeler` removed. Total experience still counts work entries only, so research
  posts no longer count (cv1: 50 -> 27 months; its expected file updated). Jake and Byungjin totals are accepted.
- Added: `resume_agent/pdfwords.py` (splits run-together sentences; used by parser and validator), wrapped
  bullet lines stay with their entry, skill sub-labels dropped, `header_text.py`, split margin dates joined.
- Sohan and Monisha layouts fixed: `parser/column_edges.py` (narrow gutter; margin dates and labels read
  with their row), hyphenated school names joined. No dedicated unit tests for these rules yet.
- Open: Ankan chips, Vishwajeet bullets, section map / line ledger for missing content, LLM tasks for the
  new issue codes, whether teaching and research posts count in total experience.


### Added 25 December 2026 (from UI feedback on 8 resumes)
- Parser: soft and Unicode hyphens read between dates (layout detection keeps the old pattern,
  `layout_date_range`); long title lines with a right-aligned range; `page_furniture.py` removes repeated
  headers/footers and fills `profile.last_updated`; `contact_extras.py` (9-digit phone beside an email,
  "www" drawn with zero width, header address); "University Projects" is filed as projects.
- Validator: `rules/evidence.py` plus `issue_caps` in `ValidatorSettings` (`confidence_version` 2).
  Icon links just before a cited line now count.
- Not done: column layouts (Sohan profile text, Ankan chips, Vishwajeet bullets, Monisha margin dates),
  keyword/font checks for misfiled lines, new LLM tasks (the new issue codes do not call the model yet).


- **Bug, not fixed:** `ReviewScorer` adds the +5 agreement bonus even to capped sections (50 -> 55,
  60 -> 65). Fix this first.
- The workflow's first model call has the 60 s limit including model load (`load_timeout_seconds` is only
  used by the benchmark). A slow-loading model would end as `needs_review`.
- The graph has no loop and no retries: validate and review each run once; at most 4 model calls.

- `Sectionizer._Run._heading_for` still holds a long ordered list of heading rules (kept together on purpose).
- `ResumeParser._assemble` knows the `Resume` field names; unknown section names go into `others`.
- The OCR link handle repair only fixes handles that nearly equal the candidate's name; other OCR slips remain.
- Single-date jobs (`2016 / 09`) cannot be resolved from the document: both totals are reported.
- `pyproject.toml` in the zip has no `[build-system]`; the user's own copy may differ.