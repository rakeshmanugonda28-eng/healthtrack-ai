# Memory — HealthTrack AI

## Status snapshot
Current phase: 3 (complete, waiting for the human's "go" before Phase 4) | Last updated: 2026-12-06 21:05 | Branch/last commit: main / 949dd9a test(app): cover form, results and error paths (the docs commit that updates this file follows it; see `git log`)
Overall: A working, secured Flask app: form, validation, results page with confidence bars, friendly errors, CSRF, security headers. Saving results and the saved-results page (Phase 4) do not exist yet. 165 tests pass.

## Phase checklist
- [x] Phase 0 Documentation  - [x] Phase 1 Setup, dataset, training  - [x] Phase 2 Prediction service  - [x] Phase 3 Flask app  - [ ] Phase 4 Save results  - [ ] Phase 5 Hardening, README, demo

## Completed tasks
- 2026-12-06 Phases 0 to 2 — see `git log` and the tags `phase-1`, `phase-2`
- 2026-12-06 Flask 3.1.3 and Flask-WTF 1.3.0 added to `requirements.txt` (b110e32) — verified by `pip check` and the existing 98 tests
- 2026-12-06 Application factory, security headers, error pages, `run.py`, `SECRET_KEY` handling (8570452)
- 2026-12-06 Symptom form and `POST /predict` with the 400, 422 and 503 paths, plus a plain `/results` (36116d9)
- 2026-12-06 Full results page, `<0.1%` rule, Design.md Condition row updated (9617687)
- 2026-12-06 `style.css` and `symptoms.js` per `Design.md` (c50ca3a) — verified by contrast calculation, headless-Chrome overflow measurements and screenshots, and a click test of the script
- 2026-12-06 `tests/conftest.py` app fixtures and `tests/test_routes.py` (67 tests) (949dd9a) — verified by `pytest`: 165 passed
- 2026-12-06 Mutation check in a scratch clone: 22 deliberate breakages of the Phase 3 code (status codes, redirect, `<0.1%`, CSRF, headers, cookie flags, secret handling, CSP, escaping, token field, alert role, disclaimer, inline script, debug flag, logging of symptom text) — every one made a test fail (one was first skipped because my search text did not match; re-run correctly and caught)

## Pending tasks
- Tag `phase-3` on the final Phase 3 commit.
- Human reviews Phase 3 (explanation given in chat) and says "go".
- Phases 4 and 5 as in `Phases.md`.

## Decisions (with why)
- D-001 Pin dependencies to versions that still support Python 3.10 — `Rules.md` section 1 says Python 3.10+, and the newest releases need 3.11 or 3.12+ — rejected: pinning the latest releases, which would silently raise the minimum Python to 3.12. Checked on 3.13.7 and 3.11.2; 3.10 itself is not installed here, so it is untested.
- D-002 `requirements.txt` lists only what the current phase needs — avoids building ahead and unused dependencies.
- D-003 Root `pytest.ini` (`pythonpath = .`) so plain `pytest` can import `ml` and `app` — human approved — rejected: `python -m pytest`.
- D-004 The model artifact has no `trained_at` timestamp — it would make two identical training runs write different files (`Phases.md` requires identical files).
- D-005 No `Co-Authored-By` trailer in commits — `Rules.md` section 7; human confirmed.
- D-006 The model is fitted on plain NumPy arrays, not DataFrames — `predict_proba` takes a bare 0/1 vector with no feature-name warning.
- D-007 CSV and JSON are written with explicit `"\n"` line endings — byte-identical files on Windows and Linux.
- D-008 Model selection: highest mean CV accuracy; a strict "greater than" keeps the simpler model on a tie.
- D-009 (superseded by D-010) Ruff ran with defaults.
- D-010 `pyproject.toml` with `[tool.ruff]`: line length 88, target `py310`, rules E, F, I, UP, B — human decision. Docstrings are still followed by hand (rule `D` is not enabled).
- D-011 `app/config.py` holds only settings that something uses. Phase 3 added `MIN_DISPLAY_PERCENT`, `SECURITY_HEADERS` and `get_secret_key()`. `DATABASE_PATH` is added in Phase 4.
- D-012 `app/messages.py` is the only home of message text; `ERR_INPUT_TOO_LONG` is built from `MAX_SYMPTOMS`.
- D-013 Input limits: 500 characters counts typed text plus ticked-box values and is checked before cleaning; 20 counts distinct symptoms; 50 applies to each cleaned symptom.
- D-014 Only `InvalidInputError` carries user text. Predictor exceptions are technical; the route maps them to `ERR_PREDICTION_UNAVAILABLE`. Model failures are logged once, in the service, at ERROR with the stack trace; symptom text is never logged.
- D-015 `tests/test_messages.py` is the only place the two assignment messages are literals. Every other test imports the constants.
- D-016 Confidences are clamped to [0, 1] and ties keep model order.
- D-017 Flask 3.1.3 and Flask-WTF 1.3.0 pinned (human approved only these two). Their own dependencies are installed by pip and left unpinned: Werkzeug 3.1.9, Jinja2 3.1.6, itsdangerous 2.2.0, click 8.5.1, blinker 1.9.0, MarkupSafe 3.0.4, WTForms 3.3.2. On Python 3.10 pip chooses older compatible versions of those (WTForms 3.3.2 itself needs 3.11). Justification: Flask is the web framework; Flask-WTF provides `CSRFProtect` for every POST form (`Rules.md` section 1).
- D-018 `SECRET_KEY` is read from the environment by `get_secret_key()`; if unset or empty, a random key is generated at startup and a warning is logged (`Architecture.md` section 10). There is no hard-coded secret (a test scans the code). A `.env` file is NOT loaded automatically (no `python-dotenv`, and the stack is fixed), so the variable must be set in the shell. A random key means sessions do not survive a restart.
- D-019 Confidences below 0.1% display as `<0.1%` (human request): `format_percent` in `routes.py`, threshold `config.MIN_DISPLAY_PERCENT`, `Design.md` section 7 updated in the same commit. Boundary: exactly 0.1% shows `0.1%`.
- D-020 The confidence bar is a native `<progress>` element, not a `div` with an inline width, because the CSP (`default-src 'self'`) blocks inline styles and `Design.md` section 11 forbids them. `Design.md` section 7 now says so (the old text asked for `role="img"`).
- D-021 Three messages were added to `messages.py` for the error pages: `ERR_PAGE_NOT_FOUND`, `ERR_SERVER`, `ERR_CSRF`. A failed CSRF check shows `ERR_CSRF` with HTTP 400. `Architecture.md` sections 8 and 9 updated.
- D-022 The header has only the "Check symptoms" link and the results page has no Save button yet. `Design.md` section 6 lists the "Saved results" link; adding it now would be a dead link to a missing page, so it arrives in Phase 4 with the page it points to.
- D-023 The pending result lives in Flask's signed session cookie (signed, compressed, not encrypted, so the user's own browser can read it). Measured worst case at the input limits: 778 bytes against a browser limit of about 4,093.
- D-024 `Design.md` edits made for implementation reasons: selected-chip colour added to the token table, button padding is 12×24 px (the spacing scale has no 20 px), and the modifier classes `.alert-neutral`, `.chip-static`, `.is-selected` are listed.
- D-025 The app logger level is set to INFO so the counts-only INFO lines appear. Werkzeug's own request log shows paths only, and symptoms travel in POST bodies, never in URLs, so they cannot appear there.

## Files created / modified
| File | Phase | Purpose / change |
|---|---|---|
| `CLAUDE.md` | 0 | Agent instructions |
| `docs/PRD.md`, `Architecture.md`, `Rules.md`, `Phases.md`, `Design.md` | 0 | Project documentation; `Architecture.md` and `Design.md` edited in Phases 1 to 3 (see D-004, D-010, D-019 to D-024) |
| `docs/Memory.md` | 1 | This file |
| `.gitignore`, `.env.example` | 1 | Ignore rules; environment variable template |
| `requirements.txt`, `requirements-dev.txt` | 1, 3 | Pinned dependencies (Flask and Flask-WTF added in Phase 3) |
| `pytest.ini`, `pyproject.toml` | 1, 2 | pytest path; ruff configuration |
| `ml/*`, `data/symptom_dataset.csv`, `models/*`, `tests/test_ml_pipeline.py` | 1 | ML pipeline, committed artifacts, 25 tests |
| `app/config.py`, `app/messages.py` | 2, 3 | Settings and messages (Phase 3 added security headers, secret key, `MIN_DISPLAY_PERCENT`, three error messages) |
| `app/services/symptoms.py`, `app/services/predictor.py` | 2 | Parsing, matching, prediction |
| `app/__init__.py` | 3 | `create_app`: config, CSRF, model load, filters, blueprint, security headers, error handlers |
| `app/routes.py` | 3 | `GET /`, `POST /predict`, `GET /results`, `format_percent` filter |
| `app/templates/base.html`, `index.html`, `results.html`, `error.html` | 3 | Page layout, form, results, error page |
| `app/static/css/style.css`, `app/static/js/symptoms.js` | 3 | The stylesheet (custom properties) and the chip-highlight script |
| `run.py` | 3 | Entry point; debug only when `FLASK_DEBUG=1` |
| `tests/conftest.py` | 2, 3 | Real-model fixture; app, client and app-factory fixtures |
| `tests/test_messages.py`, `test_symptoms.py`, `test_predictor.py` | 2 | 73 tests |
| `tests/test_routes.py` | 3 | 67 tests |

## Dependencies (one-line justification each, as `Rules.md` section 2 requires)
- scikit-learn: the models, cross-validation and metrics. pandas: reads and writes the CSV dataset. numpy: seeded random sampling and feature arrays. joblib: saves and loads the model artifact. pytest: tests. ruff: lint and format (dev only).
- Flask: the web framework. Flask-WTF: `CSRFProtect`, CSRF protection for every POST form.

## Bugs and resolutions
- The `pytest.ini` and `run.py` lines of the `Architecture.md` tree were fused by my Phase 1 edit → split in c3875b2.
- Dengue Fever `fever` probability was 0.95, outside the documented 0.6 to 0.9 range → set to 0.90 and regenerated (180fe48).
- The INFO log for an unrecognised request said `count=0` (the predictor only ever sees recognised symptoms, so it is always 0) → the route now also logs `unrecognised_count=N`, the number that matters (36116d9). The service's own `count=0` line is still emitted and is redundant but harmless.

## Verified facts
- `pytest` → 165 passed in 2.6 s on the final run (Python 3.13.7; earlier runs took about 7 s, the difference is file caching) and 6.8 s (scratch clone, Python 3.11.2, after a fresh `pip install -r requirements-dev.txt` of the new pins). Limit is 30 s.
- `ruff check .` and `ruff format --check .` → clean.
- Phase 3 completion criteria, shown with the Flask test client and CSRF protection on: empty submits → 400 with the exact message; "fever, cough, headache" → 303 then `/results` with 5 conditions (Influenza 38.8%, Strep Throat 31.7%, Pneumonia 23.2%, Common Cold 5.2%, Dengue Fever 0.9%); "xyzzy" → 422 with the exact message and no pending result; `MODEL_PATH` pointing at a missing file → the app starts, an ERROR with stack trace is logged, `GET /` is 200 without the checkbox grid, a submit is 503 with the exact message; a POST with no token or a forged token → 400, with the real form token → 303; three refreshes of `/results` → 200 each and `GET /predict` → 405.
- The real server (`python run.py`) answered over HTTP at `http://127.0.0.1:5000`: four security headers on the response, session cookie `HttpOnly; SameSite=Lax`, POST without a token → 400, with a token → 303 and the same five results, CSS served as `text/css`.
- Contrast: all 15 text and background pairs used by the CSS are at least 4.5:1 (lowest 4.86:1, secondary button hover); no colour literal sits outside `:root`.
- Layout, measured in headless Chrome with each page in an iframe of exact width: `scrollWidth` equals `clientWidth` (no horizontal scroll) for the home page, the three error states, the results page and the 404 page at 360, 768 and 1280 px. Screenshots were viewed at 360 and 1280. Method note: a first attempt with `--window-size=360` was invalid (Chrome enforces a window minimum of about 500 px, so it measured 512 px); I redid it with iframes and only the iframe numbers are reported.
- `symptoms.js` in headless Chrome: clicking a chip changes its class `chip` → `chip is-selected` → `chip`.
- Worst-case session cookie at the input limits (480 random characters, 20 terms): 778 bytes. (A first "worst case" of repeated letters measured 416 bytes only because Flask compresses the cookie, so it was not a fair test.)
- Observations, not bugs: with five matching symptoms the model gives one condition about 100% and shows `100.0%` (a rounded value of 99.95% or more); not entering a symptom counts as evidence against a condition (BernoulliNB); confidences look high because the synthetic classes are very separable.
- NOT checked: Firefox, Safari and real phones; screen readers; a full keyboard-only pass by hand; Python 3.10; Linux or macOS.

## AI usage log (feeds the README "AI usage" section)
| Tool | What it touched | What the human verified or changed |
|---|---|---|
| Claude Code (Claude Sonnet 5.5) | Phase 1: scaffold, `ml/*`, `tests/test_ml_pipeline.py`, `Memory.md` | Human approved the `CLAUDE.md` rename, `pytest.ini`, no commit trailer, and had the Phase 1 results re-run before approving Phase 2. |
| Claude Code (Claude Sonnet 5.5) | Phase 2: `app/config.py`, `app/messages.py`, `app/services/*`, four test files, `pyproject.toml` | Human specified the ruff configuration and the three demo inputs. |
| Claude Code (Claude Sonnet 5.5) | Phase 3: Flask app, templates, CSS, JS, `run.py`, `tests/test_routes.py`, `Design.md` and `Architecture.md` updates | Human approved Flask and Flask-WTF only, specified the `<0.1%` rule, the `SECRET_KEY` handling and the messages-only-from-`messages.py` rule. Full code review by the human is still to be recorded here after the Phase 3 walkthrough. |

## Next steps
1. Human runs `python run.py`, opens `http://127.0.0.1:5000`, tries the flows, and reads every Phase 3 file.
2. On "go": Phase 4: `app/db.py` (`init_db`, `save_result`, `list_results`) called from `create_app`; add `DATABASE_PATH` to `config.py`; `POST /results/save` using `session["last_result"]` only; `GET /saved` and `saved.html`; add the Save button to the results page and the "Saved results" link to the header (D-022); tests with a temporary database; confirm `instance/` stays gitignored.
3. Phase 5 candidates noticed during Phase 3: cap the request body size (`MAX_CONTENT_LENGTH`) so an oversized POST is rejected before parsing; decide how to show confidences of 99.95% or more (see Observations); the README must say that a `.env` file is not loaded automatically (D-018) and that the scores come from synthetic data.
