---
name: session-handoff
description: Update the project's handoff documents (SESSION_CONTEXT.md, PROGRESS.md, TODO.md) so a new session starts with accurate knowledge. Use this whenever the user says they are wrapping up, ending or pausing the session, asks for a handoff, summary of progress or "update the docs", or after a phase or feature is finished, even if they don't name the files.
---

# Session handoff

The next session knows only what these files say. A wrong line is worse than a missing one,
because it will be trusted. Record what you can show, and mark the rest as unconfirmed.

## 1. Collect the facts
- Read `SESSION_CONTEXT.md`, `PROGRESS.md` and `TODO.md`.
- See what changed: `git status` and `git diff --stat` if this is a git repository; otherwise use
  the files touched in this session.
- Run `pytest`. Note passed, failed and skipped counts, and the Python version. If you cannot
  run it, write "not run". Do not copy an older count as if it were current.

## 2. Update the files
Edit the parts that changed and leave the rest. Keep the user's wording and notes.

| File | What goes in |
|---|---|
| `SESSION_CONTEXT.md` | Date, "State at a glance", decisions with their reason, layout and commands if they changed, test status, known points |
| `PROGRESS.md` | What was finished, test results, measurements such as model timings |
| `TODO.md` | Tick or remove finished items; add new gaps and follow-ups |

For each decision, give the reason in a few words ("auto-fixes dropped: the parser already does
them"), so a later session does not reopen it.

Separate three things clearly:
- **Verified:** run or observed in this session.
- **Reported:** the user said so (for example, results on their own machine).
- **Unconfirmed:** changed or delivered, but nobody has run it.

Do not put secrets or personal data from resumes (names, phone numbers, emails) in these files.

## 3. Check and report
- Every file and command you mention exists.
- The three files agree with each other on the phase and the test counts.
- Tell the user which files changed, what is still unconfirmed, and the suggested next step, in a
  few lines.
