# Memory — HealthTrack AI

## Status snapshot
Current phase: 4 (complete, waiting for the human's "go" before Phase 5) | Last updated: 2026-12-06 21:35 | Branch/last commit: main / 6bc14b2 test: cover persistence and tampered save requests (the docs commit that updates this file follows it; see `git log`)
Overall: A working, secured Flask app: form, validation, results with confidence bars, **saving results to SQLite and a saved-results page**, friendly errors, CSRF, security headers. The README, the final security pass and the demo (Phase 5) do not exist yet. 230 tests pass.

## Phase checklist
- [x] Phase 0 Documentation  - [x] Phase 1 Setup, dataset, training  - [x] Phase 2 Prediction service  - [x] Phase 3 Flask app  - [x] Phase 4 Save results  - [ ] Phase 5 Hardening, README, demo

## Completed tasks
- 2026-12-06 Phases 0 to 3 — see `git log` and the tags `phase-1`, `phase-2`, `phase-3`
- 2026-12-06 Flask 3.1.3 and Flask-WTF 1.3.0 added to `requirements.txt` (b110e32) — verified by `pip check` and the existing 98 tests
- 2026-12-06 Application factory, security headers, error pages, `run.py`, `SECRET_KEY` handling (8570452)
- 2026-12-06 Symptom form and `POST /predict` with the 400, 422 and 503 paths, plus a plain `/results` (36116d9)
- 2026-12-06 Full results page, `<0.1%` rule, Design.md Condition row updated (9617687)
- 2026-12-06 `style.css` and `symptoms.js` per `Design.md` (c50ca3a) — verified by contrast calculation, headless-Chrome overflow measurements and screenshots, and a click test of the script
- 2026-12-06 `tests/conftest.py` app fixtures and `tests/test_routes.py` (67 tests) (949dd9a) — verified by `pytest`: 165 passed
- 2026-12-06 Mutation check in a scratch clone: 22 deliberate breakages of the Phase 3 code (status codes, redirect, `<0.1%`, CSRF, headers, cookie flags, secret handling, CSP, escaping, token field, alert role, disclaimer, inline script, debug flag, logging of symptom text) — every one made a test fail (one was first skipped because my search text did not match; re-run correctly and caught)
- 2026-12-06 Pre-Phase-4 checks (human request): cookie flags and `ERR_CSRF` were already correct, so no fix commits were needed (see Verified facts)
- 2026-12-06 `>99.9%` display rule next to `<0.1%`, with `Design.md` section 7 (14deaf0)
- 2026-12-06 `app/db.py` (`init_db`, `save_result`, `list_results`, `StorageError`), `DATABASE_PATH`, `init_db` in `create_app`, temporary test databases, `tests/test_db.py` (88d391d) — verified by `pytest`
- 2026-12-06 `POST /results/save`, `GET /saved`, `saved.html`, Save button, Saved results nav link, flash message, shared `_conditions.html`, `Architecture.md` and `Design.md` synced (be92bca)
- 2026-12-06 Route tests for saving, tampering, injection and failures; AST test that SQL is never string-built (6bc14b2) — verified by `pytest`: 230 passed
- 2026-12-06 Mutation check in a scratch clone: 30 deliberate breakages of the Phase 4 code (form-sourced saves, no session pop, wrong status codes, string-built SQL, missing commit, unescaped output, missing CSRF token, swallowed errors, logging symptoms and more). The first run let 3 survive (two string-built-SQL variants and an unescaped condition name); I strengthened the tests (an AST check, an HTML-looking condition name) and the second run caught all 30

## Pending tasks
- Tag `phase-4` on the final Phase 4 commit.
- Human reviews Phase 4 (explanation given in chat), tries the save flow in the browser, and says "go".
- Phase 5 as in `Phases.md`.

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
- D-011 `app/config.py` holds only settings that something uses. Phase 3 added `MIN_DISPLAY_PERCENT`, `SECURITY_HEADERS` and `get_secret_key()`. Phase 4 added `DATABASE_PATH`, `SAVED_RESULTS_LIMIT` and `MAX_DISPLAY_PERCENT`.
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
- D-022 (done in Phase 4) The header had only "Check symptoms" and the results page had no Save button, because the "Saved results" link would have been dead. Both arrived with the `/saved` page in be92bca.
- D-023 The pending result lives in Flask's signed session cookie (signed, compressed, not encrypted, so the user's own browser can read it). Measured worst case at the input limits: 778 bytes against a browser limit of about 4,093.
- D-024 `Design.md` edits made for implementation reasons: selected-chip colour added to the token table, button padding is 12×24 px (the spacing scale has no 20 px), and the modifier classes `.alert-neutral`, `.chip-static`, `.is-selected` are listed.
- D-025 The app logger level is set to INFO so the counts-only INFO lines appear. Werkzeug's own request log shows paths only, and symptoms travel in POST bodies, never in URLs, so they cannot appear there.
- D-026 `>99.9%` display rule (human request), mirror of D-019: confidences above 99.9% show as `>99.9%`, never `100.0%`. Threshold `config.MAX_DISPLAY_PERCENT`; exactly 99.9% shows `99.9%`; the bar still uses the real value. Done in `format_percent` with `Design.md` section 7 in the same commit (14deaf0). Real examples: Migraine and Urinary Tract Infection now show `>99.9%`.
- D-027 **After a successful save, `last_result` is removed from the session** (human request). A repeated Save (a click after the response arrived, the back button, a refresh-and-resend) finds nothing pending and gets `ERR_NOTHING_TO_SAVE` instead of a duplicate row. Refreshing `/saved` is a GET and never saves. **Known limit, measured:** the session is a cookie, so two requests that are truly simultaneous both carry the old cookie and both save (the proof run showed 2 rows). Closing that gap needs a server-side token plus a UNIQUE column (a schema change) or a button-disabling script; not done, offered as a Phase 5 option. On a failed save the pending result is kept, so the retry works.
- D-028 Database failures: all three `db.py` functions raise `StorageError` (no user text; chains the sqlite3 error; logged once at ERROR with the stack trace inside `db.py`). The write-failure row of the `Architecture.md` section 8 matrix: `routes.save` shows `ERR_SAVE_FAILED` above the results with HTTP 500, results and Save button stay. A failed read on `/saved` goes to a `StorageError` error handler: `ERR_SERVER` on `error.html`, HTTP 500 (a new matrix row). `init_db` failing at startup **stops the app** (fail fast), unlike the model, which degrades to 503: an app whose saves cannot work should not look healthy.
- D-029 New message `ERR_SAVE_FAILED` = `We could not save your result. Please try again.` The matrix only said "friendly message"; a specific one tells the user the save failed, not something generic. Added to `messages.py`, `Architecture.md` section 9 and `test_messages.py`.
- D-030 `ERR_NOTHING_TO_SAVE` travels across the redirect with Flask's `flash()` (stored in the session cookie, shown once) and is rendered in `base.html` as the neutral `role="status"` message that `Design.md` section 7 already describes.
- D-031 Saved data model as in `Architecture.md` section 6: `symptoms` holds only the recognised symptom keys and `predictions` the five `{condition, confidence}` items; unrecognised text is not stored. Consequence: SQL-injection-style text typed into the form never reaches the database at all (it is unrecognised and dropped). The criterion is therefore proven two ways: at the database layer, and with a hand-built pending result in the session (the worst case), which is stored exactly as given and shown HTML-escaped.
- D-032 `list_results` orders by `id DESC`, not by `created_at`: timestamps have one-second resolution and can tie, ids never do. Timestamps are stored as UTC ISO 8601 text and shown by the `timestamp` filter as `6 Dec 2026, 19:30 UTC`.
- D-033 The results page and each saved card use one template macro (`_conditions.html`) so the rows cannot drift apart; a saved card shows all saved predictions with bars (`Design.md` section 6 says "top predictions"; the snapshot holds five and all five are shown). One CSS rule was added for the gap between chips and rows.
- D-034 Tests never touch `instance/healthtrack.db`: an autouse fixture in `conftest.py` points the default database path at a temporary file and `make_app` always passes its own (`Rules.md` section 6). Checked: after the full test run `instance/` does not exist.
- D-035 The pre-Phase-4 checks needed no fix commits: `SESSION_COOKIE_HTTPONLY=True` and `SESSION_COOKIE_SAMESITE="Lax"` are set in `create_app` (`app/__init__.py`), and `ERR_CSRF` was already in `messages.py` and `Architecture.md` section 9. No `Secure` flag is set: the app is served over plain HTTP on localhost, and `Rules.md` section 5 does not ask for it (worth a sentence in the README for real deployments).

## Files created / modified
| File | Phase | Purpose / change |
|---|---|---|
| `CLAUDE.md` | 0 | Agent instructions |
| `docs/PRD.md`, `Architecture.md`, `Rules.md`, `Phases.md`, `Design.md` | 0 | Project documentation; `Architecture.md` and `Design.md` edited in Phases 1 to 3 (see D-004, D-010, D-019 to D-024, D-026 to D-033) |
| `docs/Memory.md` | 1 | This file |
| `.gitignore`, `.env.example` | 1 | Ignore rules; environment variable template |
| `requirements.txt`, `requirements-dev.txt` | 1, 3 | Pinned dependencies (Flask and Flask-WTF added in Phase 3) |
| `pytest.ini`, `pyproject.toml` | 1, 2 | pytest path; ruff configuration |
| `ml/*`, `data/symptom_dataset.csv`, `models/*`, `tests/test_ml_pipeline.py` | 1 | ML pipeline, committed artifacts, 25 tests |
| `app/config.py`, `app/messages.py` | 2, 3, 4 | Settings and messages (Phase 3 added security headers, secret key, `MIN_DISPLAY_PERCENT`, three error messages; Phase 4 added `MAX_DISPLAY_PERCENT`, `DATABASE_PATH`, `SAVED_RESULTS_LIMIT`, `ERR_SAVE_FAILED`) |
| `app/db.py` | 4 | SQLite storage: `init_db`, `save_result`, `list_results`, `StorageError` |
| `app/services/symptoms.py`, `app/services/predictor.py` | 2 | Parsing, matching, prediction |
| `app/__init__.py` | 3, 4 | `create_app`: config, CSRF, database init, model load, filters, blueprint, security headers, error handlers (Phase 4 added `init_db` and the `StorageError` handler) |
| `app/routes.py` | 3, 4 | `GET /`, `POST /predict`, `GET /results`, `format_percent` filter (Phase 4 added `POST /results/save`, `GET /saved`, `timestamp` filter and the `>99.9%` rule) |
| `app/templates/base.html`, `index.html`, `results.html`, `error.html` | 3, 4 | Page layout, form, results, error page (Phase 4: Saved results link, flash messages, Save button, save-error alert) |
| `app/templates/saved.html`, `_conditions.html` | 4 | Saved-results page; the shared condition-rows macro |
| `app/static/css/style.css`, `app/static/js/symptoms.js` | 3, 4 | The stylesheet (custom properties; one spacing rule added in Phase 4) and the chip-highlight script |
| `run.py` | 3 | Entry point; debug only when `FLASK_DEBUG=1` |
| `tests/conftest.py` | 2, 3, 4 | Real-model fixture; app, client and app-factory fixtures; temporary database fixtures (Phase 4) |
| `tests/test_messages.py`, `test_symptoms.py`, `test_predictor.py` | 2 | 73 tests |
| `tests/test_routes.py` | 3, 4 | 103 tests (67 in Phase 3, plus 36 in Phase 4 including the `>99.9%` rule) |
| `tests/test_db.py` | 4 | 29 tests |

## Dependencies (one-line justification each, as `Rules.md` section 2 requires)
- scikit-learn: the models, cross-validation and metrics. pandas: reads and writes the CSV dataset. numpy: seeded random sampling and feature arrays. joblib: saves and loads the model artifact. pytest: tests. ruff: lint and format (dev only).
- Flask: the web framework. Flask-WTF: `CSRFProtect`, CSRF protection for every POST form.
- Phase 4 added **no** dependency (`sqlite3`, `json` and `datetime` are in the standard library; `markupsafe`, used only in a test, ships with Flask).

## Bugs and resolutions
- The `pytest.ini` and `run.py` lines of the `Architecture.md` tree were fused by my Phase 1 edit → split in c3875b2.
- Dengue Fever `fever` probability was 0.95, outside the documented 0.6 to 0.9 range → set to 0.90 and regenerated (180fe48).
- A first draft of a database test contained a meaningless assertion (`count == count // 1 or "?" in source`) that could never fail; I caught it on re-reading, before running, and replaced it with an AST-based check (the mutation run later confirmed it catches string-built SQL).
- The INFO log for an unrecognised request said `count=0` (the predictor only ever sees recognised symptoms, so it is always 0) → the route now also logs `unrecognised_count=N`, the number that matters (36116d9). The service's own `count=0` line is still emitted and is redundant but harmless.

## Verified facts
- `pytest` → 230 passed in about 5 s (Python 3.13.7) and 5.8 s (scratch clone, Python 3.11.2). Limit is 30 s. `ruff check .` and `ruff format --check .` → clean. Per file: 25 ml pipeline, 5 messages, 39 symptoms, 29 predictor, 29 db, 103 routes.
- **Pre-Phase-4 checks, real output (Flask test client, CSRF on):** `GET /` returns `Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`; the session cookie on `GET /` and on the 303 after `POST /predict` is `session=...; HttpOnly; Path=/; SameSite=Lax`. Flags are configured at `app/__init__.py` lines 74-75. `ERR_CSRF` is at `app/messages.py` line 20 and in `Architecture.md` section 9.
- **Phase 4 completion criteria, shown with the Flask test client, CSRF protection on, and a temporary database:**
  - Save → 303 to `/saved`; the newest card is first with `6 Dec 2026, 16:03 UTC`, symptoms Fever / Cough / Headache and the same five percentages as the results page (Influenza 38.8%, Strep Throat 31.7%, Pneumonia 23.2%, Common Cold 5.2%, Dengue Fever 0.9%).
  - Tampered POST (symptoms, condition, confidence, predictions, created_at, id): 303, the stored row held the real session values (`["burning_urination", "frequent_urination"]`, Urinary Tract Infection), no trace of "Fake Disease" or 1999. Tampered POST with nothing pending: 303 home, 0 rows. Forged cookie plus bad token: 400, 0 rows.
  - Nothing pending: 303 to `/`, message exactly `There is no result to save. Please check your symptoms first.`, shown once, 0 rows.
  - Injection: typed into the form, `fever, '); DROP TABLE saved_results;--` stores only `["fever"]`. Worst case forced into a pending result: stored byte-for-byte (`'); DROP TABLE saved_results;--`, `<script>alert(1)</script>`, a condition `Fake <b>bold</b>`), the table still exists, `/saved` returns 200 and shows `&#39;); ...` and `&lt;script&gt;...`, with no raw `<script>` or `<b>` in the page; the next normal save works.
  - Write failure (database path made a folder): 500, alert `We could not save your result. Please try again.`, 5 conditions still on screen, Save button present, nothing leaked (no "sqlite", "Traceback" or path); after the path was fixed, Save again → 303 and 1 new row. Unreadable database on `/saved`: 500 with the friendly page.
  - Double click: second Save after the first response → 303 home with the nothing-to-save message, 1 row; 3 refreshes of `/saved` add no rows. **Known limit:** two requests carrying the same old cookie saved 2 rows (D-027).
  - `git check-ignore -v instance/healthtrack.db` → `.gitignore:12:instance/`; with the real app running and `instance/healthtrack.db` created, `git status` was clean.
- The real server (`python run.py`) answered `GET /` and `GET /saved` with 200 after the restart and created `instance/healthtrack.db`.
- Layout, headless Chrome with iframes of exact width: no horizontal scroll (`scrollWidth` equals `clientWidth`) for the empty saved page, a saved page with hostile text and a 60-character condition name, the results page, the save-failed page and the home page with the nothing-to-save message, at 360, 768 and 1280 px. The 360 px screenshot of `/saved` was viewed: header with two links fits, cards stack, long text wraps.
- Carried over from Phase 3: contrast pairs all at least 4.5:1; `symptoms.js` chip toggle; worst-case session cookie 778 bytes.
- Observations, not bugs: after saving, the results page is gone (Back goes home, because the pending result was removed, D-027); a hostile symptom key is shown by `display_name` lower-cased with underscores turned into spaces, which is harmless text; saved percentages come from the stored full-precision value (for example 0.99999...) and display as `>99.9%`.
- NOT checked: Firefox, Safari and real phones; screen readers; a full keyboard-only pass by hand; Python 3.10; Linux or macOS; two truly concurrent requests against the real server (only simulated with a replayed cookie).

### Phase 3 facts (kept from the Phase 3 notes)
- Phase 3 completion criteria, shown with the Flask test client and CSRF protection on: empty submits → 400 with the exact message; "fever, cough, headache" → 303 then `/results` with 5 conditions (Influenza 38.8%, Strep Throat 31.7%, Pneumonia 23.2%, Common Cold 5.2%, Dengue Fever 0.9%); "xyzzy" → 422 with the exact message and no pending result; `MODEL_PATH` pointing at a missing file → the app starts, an ERROR with stack trace is logged, `GET /` is 200 without the checkbox grid, a submit is 503 with the exact message; a POST with no token or a forged token → 400, with the real form token → 303; three refreshes of `/results` → 200 each and `GET /predict` → 405.
- The real server (`python run.py`) answered over HTTP at `http://127.0.0.1:5000`: four security headers on the response, session cookie `HttpOnly; SameSite=Lax`, POST without a token → 400, with a token → 303 and the same five results, CSS served as `text/css`.
- Contrast: all 15 text and background pairs used by the CSS are at least 4.5:1 (lowest 4.86:1, secondary button hover); no colour literal sits outside `:root`.
- Layout, measured in headless Chrome with each page in an iframe of exact width: `scrollWidth` equals `clientWidth` (no horizontal scroll) for the home page, the three error states, the results page and the 404 page at 360, 768 and 1280 px. Screenshots were viewed at 360 and 1280. Method note: a first attempt with `--window-size=360` was invalid (Chrome enforces a window minimum of about 500 px, so it measured 512 px); I redid it with iframes and only the iframe numbers are reported.
- `symptoms.js` in headless Chrome: clicking a chip changes its class `chip` → `chip is-selected` → `chip`.
- Worst-case session cookie at the input limits (480 random characters, 20 terms): 778 bytes. (A first "worst case" of repeated letters measured 416 bytes only because Flask compresses the cookie, so it was not a fair test.)
- Observations, not bugs: with five matching symptoms the model gives one condition about 100% and showed `100.0%`; Phase 4 now shows `>99.9%`, D-026; not entering a symptom counts as evidence against a condition (BernoulliNB); confidences look high because the synthetic classes are very separable.
- NOT checked: Firefox, Safari and real phones; screen readers; a full keyboard-only pass by hand; Python 3.10; Linux or macOS.

## AI usage log (feeds the README "AI usage" section)
| Tool | What it touched | What the human verified or changed |
|---|---|---|
| Claude Code (Claude Sonnet 5.5) | Phase 1: scaffold, `ml/*`, `tests/test_ml_pipeline.py`, `Memory.md` | Human approved the `CLAUDE.md` rename, `pytest.ini`, no commit trailer, and had the Phase 1 results re-run before approving Phase 2. |
| Claude Code (Claude Sonnet 5.5) | Phase 2: `app/config.py`, `app/messages.py`, `app/services/*`, four test files, `pyproject.toml` | Human specified the ruff configuration and the three demo inputs. |
| Claude Code (Claude Sonnet 5.5) | Phase 3: Flask app, templates, CSS, JS, `run.py`, `tests/test_routes.py`, `Design.md` and `Architecture.md` updates | Human approved Flask and Flask-WTF only, specified the `<0.1%` rule, the `SECRET_KEY` handling and the messages-only-from-`messages.py` rule. Full code review by the human is still to be recorded here after the Phase 3 walkthrough. |
| Claude Code (Claude Sonnet 5.5) | Phase 4: `app/db.py`, save and saved routes, templates, CSS rule, `tests/test_db.py`, route tests, the `>99.9%` rule, `Design.md` and `Architecture.md` updates | Human asked for the pre-checks (cookie flags, CSRF message), the `>99.9%` rule, the Saved results link, removing `last_result` after saving, and handling the database-write-failure row; human to review and run the save flow in the browser. |

## Next steps
1. Human runs `python run.py` (or uses the server already running), opens `http://127.0.0.1:5000`, follows the click path in the Phase 4 message, and reads every Phase 4 file (`app/db.py` first).
2. On "go": Phase 5 per `Phases.md`: security pass against `Rules.md` section 5; README (setup, run, test, design choices, AI usage from this file, limitations: synthetic data, not medical advice, `.env` not auto-loaded, no `Secure` cookie flag on plain HTTP); demo rehearsal.
3. Candidates for Phase 5 noticed so far, each to be agreed with the human before building: cap the request body (`MAX_CONTENT_LENGTH`); close the simultaneous double-submit gap (D-027) with a server-side token and a UNIQUE column or a small script that disables the button; decide whether results should stay viewable after saving.
