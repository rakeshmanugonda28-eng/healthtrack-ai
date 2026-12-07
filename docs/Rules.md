# Rules — Development Rules and Constraints

These rules bind the AI agent (and the human) for the whole project. If a rule blocks necessary work, **stop and ask**; do not silently break it. Where this file and another document disagree, stop and report the conflict.

## 1. Required stack

| Area | Use |
|---|---|
| Language | Python 3.10+ |
| Web | Flask (application factory + one blueprint), Jinja2 templates |
| CSRF | Flask-WTF `CSRFProtect` (no WTForms form classes) |
| ML | scikit-learn, pandas, numpy, joblib |
| Database | SQLite via the standard-library `sqlite3` module |
| Tests | pytest |
| Lint/format | ruff (dev dependency) |
| Frontend | Plain HTML, one CSS file, one small JS file. No build tools. |

## 2. Avoid

| Avoid | Reason |
|---|---|
| Django, FastAPI, React/Vue/Angular, Tailwind/Bootstrap CDNs | Over-scoped for this task; harder to explain; CDNs conflict with the CSP. |
| SQLAlchemy or any ORM | One table; plain SQL is clearer. |
| TensorFlow, PyTorch, transformers, any LLM or external API at runtime | Overkill and unexplainable on 2,000 rows; the app must work offline. |
| Authentication, user accounts, Docker, CI, deployment config | Out of scope (`PRD.md` section 4). |
| Real patient data or real medical claims | The dataset is synthetic and says so. |
| Copying code from other repositories or tutorials without understanding and rewriting it | The author must explain every line. |
| `print()` for diagnostics, global mutable state, wildcard imports, bare `except:` | Code quality. |
| Inline `<script>` or inline event handlers | Blocked by the CSP. |
| Adding a dependency without need | Every new package needs a one-line justification in `Memory.md`. |

## 3. Coding standards and naming

- Follow **PEP 8**. Run `ruff check .` and `ruff format .` before every commit.
- **Type hints** on every function signature. **Docstrings** on every public function, class and module (one-line summary; add arguments/returns when not obvious).
- Names: `snake_case` for functions, variables, modules and files; `PascalCase` for classes; `UPPER_SNAKE_CASE` for constants. Templates and static files: lowercase with underscores.
- Symptom keys are lowercase `snake_case` (`sore_throat`). Display names are derived with `display_name()`, never hand-typed in templates.
- Functions do one thing and stay under about 30 lines. If a function needs a long comment to explain what it does, split it.
- Comments explain **why**, not what.
- User-facing text lives **only** in `app/messages.py` (and templates for static page copy). Never repeat the assignment's two message strings in application code; the only other place they appear is the guard test in `tests/` that asserts the exact literals.
- Magic numbers live in `app/config.py` or `ml/` constants.
- Imports order: standard library, third-party, local.
- **Exception: `ml/train.py`.** It is written as one top-to-bottom script with numbered steps so the training flow can be read in one pass. Its `train()` function is longer than 30 lines, it has no type hints, and some numbers (0.2, 5, 3, 4) are written in place instead of named constants. Behaviour is covered by `tests/test_ml_pipeline.py`.

## 4. Error handling and logging

- Raise **specific exceptions** (`InvalidInputError`, `NoRecognizedSymptomsError`, `ModelUnavailableError`, `PredictionError`). Catch them at the route boundary and map them to messages and HTTP codes using the matrix in `Architecture.md` section 8.
- Never show a stack trace, file path or exception text to a user.
- Never swallow an exception silently. Either handle it meaningfully or log it and re-raise.
- Use the `logging` module (`logger = logging.getLogger(__name__)`). Levels: `INFO` for expected events (for example "no recognised symptoms, count=2"), `WARNING` for recoverable oddities, `ERROR` with `exc_info=True` for failures.
- **Never log symptom content, saved results or session data.** Log counts and ids only (health data is sensitive).
- Validate at the boundary (routes/services), then trust internal types.

## 5. Security requirements

1. CSRF protection on **every** POST (`CSRFProtect` + `csrf_token()` in each form).
2. Keep Jinja **auto-escaping on**. Never use `|safe` or `Markup` on user-derived data.
3. **Parameterised SQL only** (`?` placeholders). No string-built queries.
4. Enforce input limits from `config.py` (500 characters total, 20 symptoms, 50 characters each) before any processing.
5. Saved results come from `session["last_result"]` (server-computed), **never** from form fields.
6. `SECRET_KEY` comes from the environment. No secrets, keys or real `.env` in git. Provide `.env.example` only.
7. Session cookie flags: `HttpOnly`, `SameSite=Lax`.
8. Security headers on every response: `Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`.
9. Debug mode is off unless `FLASK_DEBUG=1`.
10. Load only model files we generated (joblib/pickle is unsafe for untrusted files). Never accept a model upload.
11. No PII is collected. No external network calls at runtime.
12. Pin dependency versions. Do not add packages with known vulnerabilities.
13. Cap the request body (added in Phase 5, at the human's request): Flask's `MAX_CONTENT_LENGTH` is set from `config.MAX_REQUEST_BYTES` (16 KiB). An oversized request gets a friendly 413 before it is parsed, and a body with no declared size (chunked) is refused the same way.

## 6. Testing requirements

- Framework: pytest. Tests must run **offline** in under 30 seconds with `pytest`.
- Use a temporary database and the real committed model (fast) via fixtures in `conftest.py`. Tests never touch `instance/healthtrack.db`.
- Minimum coverage of behaviour:

| Area | Must test |
|---|---|
| Parsing | Empty, whitespace-only, commas-only, duplicates, mixed case, hyphens, too many symptoms, too long |
| Matching | Direct match, alias match, unrecognised terms |
| Predictor | Returns top 5 sorted, confidences between 0 and 1 (and sum to at most 1), at least 3 results, deterministic, all-unrecognised raises `NoRecognizedSymptomsError`, missing model raises `ModelUnavailableError` |
| Routes | Empty submit shows exactly `Please enter at least one symptom`; valid submit reaches results with at least 3 conditions and percentages; no-prediction shows exactly `Unable to predict conditions at this time`; save works; `/saved` lists it; saving with nothing pending is handled; POST without CSRF token is rejected (use a config that enables CSRF in that one test) |
| Database | Save/list round-trip; newest first; SQL-injection-style input is stored as plain text |
| ML pipeline | Dataset generation is deterministic and has no all-zero rows; training writes both artifacts; test metrics meet targets (top-1 ≥ 0.70, top-3 ≥ 0.90) |
| Messages | The two assignment strings equal their exact literals |

- Name tests `test_<behaviour>_<condition>`, for example `test_predict_rejects_empty_symptoms`.
- A bug fix starts with a failing test.
- Never weaken or delete a test to make it pass.

## 7. Git rules

- Repository name: `healthtrack-ai`. Public. Default branch: `main`.
- **Small, logical commits** using Conventional Commits: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:` (optional scope, e.g. `feat(ml):`). Imperative mood, subject under 72 characters, a body when the *why* is not obvious.
- One logical change per commit. Do not mix refactors with features. Do not commit broken tests.
- Tag the end of each phase: `phase-1` … `phase-5`.
- Never commit: virtual environments, `__pycache__`, `instance/`, `.env`, IDE folders.
- Do commit: the dataset CSV and the trained model artifacts (so reviewers can run the app immediately).
- AI involvement is disclosed in the README's AI usage section (fed by the AI usage log in `Memory.md`). Commit messages describe the change, not the tool.

## 8. What the AI agent should and should not do

**Should**
1. Read `docs/Rules.md`, `docs/Memory.md` and `docs/Phases.md` at the start of **every** session.
2. Work on **one phase at a time**, in order. Finish and verify it before starting the next.
3. **Inspect the actual code** before changing it. Never assume a feature exists because a document says so; open the file or run it.
4. **Search the codebase for existing functionality** before writing new code, so nothing is duplicated.
5. Make the smallest change that satisfies the task.
6. Run `ruff` and `pytest` after each task and report the real output.
7. Update `docs/Memory.md` after each task or phase.
8. Ask the human a question when a requirement is genuinely ambiguous and no decision exists in `PRD.md` section 8. Do not invent features.
9. Keep documentation in sync: if code diverges from `Architecture.md`, update the document in the same commit.

**Should not**
1. Build ahead of the current phase or add features not in `PRD.md`.
2. Rewrite, rename, reformat or reorganise code that is unrelated to the current task.
3. Create a second implementation of something that already exists (a second parser, a second DB helper, a second message constant).
4. Change the exact assignment messages, route names, or file structure without updating all documents and asking first.
5. Add dependencies, tools or frameworks outside section 1 without asking.
6. Claim something works without running it.
7. Delete or edit tests to get a green run.
8. Commit secrets, generated caches, or the local database.
9. Continue to the next phase without the human's explicit "go".

## 9. Explainability duty (the human must be able to defend this work)

The author will be interviewed on this code and records a walkthrough video. After **each phase**, before asking for "go", the agent must give the human, in plain language:

1. **What** was built (files and their roles).
2. **Why** each key choice was made and what the alternative was.
3. **How it works**, step by step, using one concrete example.
4. **Five likely interview questions** with short model answers.
5. **What the human should personally verify** (commands to run and what they should see).

Prefer simple, readable code over clever code. If a piece of code would need a long explanation, simplify it.

## 10. `docs/Memory.md` format

Create it when Phase 1 begins. Keep it concise, factual and current. Update after each task and at the end of every phase. Use this structure:

```markdown
# Memory — HealthTrack AI

## Status snapshot
Current phase: N | Last updated: YYYY-MM-DD HH:MM | Branch/last commit: <hash> <subject>
Overall: <one sentence>

## Phase checklist
- [x] Phase 0 Documentation  - [ ] Phase 1 ...  (update as you go)

## Completed tasks
- YYYY-MM-DD <task> (files) — verified by <command + result>

## Pending tasks
- ...

## Decisions (with why)
- D-001 <decision> — <reason> — <alternative rejected>

## Files created / modified
| File | Phase | Purpose / change |

## Bugs and resolutions
- <symptom> → <root cause> → <fix> (commit)

## Verified facts
- <command run> → <actual result>   (only things actually checked)

## AI usage log (feeds the README "AI usage" section)
| Tool | What it touched | What the human verified or changed |

## Next steps
1. ...
```

## 11. Definition of done (every task)

- [ ] Behaviour matches `PRD.md` and the exact message strings.
- [ ] Code follows sections 3–5.
- [ ] Tests added or updated and passing (`pytest`).
- [ ] `ruff check .` and `ruff format --check .` clean.
- [ ] No duplicated functionality, no unrelated edits.
- [ ] Documents updated if anything changed; `Memory.md` updated.
- [ ] Committed with a Conventional Commit message.
