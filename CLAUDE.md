# CLAUDE.md — HealthTrack AI

A Flask + scikit-learn symptom-checker web app built for the AidenAI "Build round". The project is **documentation-driven and phase-based**.

## At the start of every session
1. Read `docs/Rules.md` (the rules you must obey).
2. Read `docs/Memory.md` (current progress, decisions, next steps). If it does not exist, you are starting Phase 1: create it using the format in `Rules.md` section 10.
3. Read `docs/Phases.md` and find the current phase.
4. Read `docs/PRD.md`, `docs/Architecture.md` and `docs/Design.md` when your task touches requirements, structure or UI.

## Non-negotiables
- Work on **one phase at a time**. Do not start the next phase until the human says "go".
- Inspect the real code before changing it. Never assume something is implemented.
- Search for existing functionality before adding new code. No duplicate logic, no unrelated edits.
- Exact user-facing messages (defined in `app/messages.py`, never retyped elsewhere):
  - `Please enter at least one symptom`
  - `Unable to predict conditions at this time`
- Stack is fixed: Python, Flask, scikit-learn, SQLite (`sqlite3`), pytest, ruff. Ask before adding anything else.
- After each task: run `ruff check .` and `pytest`, update `docs/Memory.md`, commit with a Conventional Commit message.
- After each phase: give the plain-language explanation required by `Rules.md` section 9 (the human must be able to defend every line in an interview).
- Ask the human when something is truly ambiguous. Do not invent features.

## Commands (setup, `SECRET_KEY` and run steps for each shell are in `README.md`)
- Generate dataset: `python -m ml.generate_dataset`
- Train and evaluate: `python -m ml.train`
- Run the app: `python run.py`
- Tests: `pytest`
- Lint/format: `ruff check .` and `ruff format .`
