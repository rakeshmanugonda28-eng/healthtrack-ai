# Phases — Development Roadmap

Total estimate: about **6 hours** of build work, split into five phases. The assignment is due **Tue 8 Dec 2026, 6:27 PM IST**.

## How phases work

1. Read `Rules.md`, `Memory.md` and this file at the start of each session.
2. Complete **one phase at a time**. Do not start the next until the current phase's completion criteria are met **and** the human says "go".
3. At the end of each phase:
   - Run `ruff check .`, `ruff format --check .` and `pytest`.
   - Update `docs/Memory.md`.
   - Commit (Conventional Commits) and tag `phase-N`.
   - Give the explainability summary required by `Rules.md` section 9.
4. If a phase uncovers a problem with the plan, stop and update the documents before continuing.

## Schedule

| When (IST) | Work |
|---|---|
| Sun 6 Dec, evening | Phase 0 (documentation) done. Phase 1 can start if time allows. |
| Mon 7 Dec | Phases 1 to 4 |
| Mon 7 Dec, night | Phase 5 up to "README complete" |
| Tue 8 Dec, morning | Fresh-clone test, record video, **submit by 12:00** (6.5 h buffer) |

---

## Phase 0 — Documentation (done)

- **Objective:** Establish the documentation-driven workflow.
- **Deliverables:** `PRD.md`, `Architecture.md`, `Rules.md`, `Phases.md`, `Design.md`, `CLAUDE.md`.
- **Completion criteria:** The five documents are consistent (messages, routes, file names, phase names).

---

## Phase 1 — Project setup, mock dataset, model training and evaluation (about 1 h 15 min) — done, tag `phase-1`

**Objectives:** A reproducible ML pipeline that produces a trained model and honest metrics.

**Tasks**
1. Create `docs/Memory.md` (format in `Rules.md` section 10).
2. Initialise git; add `.gitignore`, `requirements.txt`, `requirements-dev.txt`, `.env.example`; create a virtual environment and install dependencies.
3. Create the folder skeleton from `Architecture.md` section 3 (empty packages only).
4. `ml/profiles.py`: 10 conditions with core/occasional symptom probabilities over the 26-symptom vocabulary.
5. `ml/generate_dataset.py`: seeded generator, 200 rows per condition, no all-zero rows, writes `data/symptom_dataset.csv`.
6. `ml/train.py`: stratified split, 5-fold CV comparison of three models, selection rule, test-set evaluation, saves `models/model.joblib` and `models/metrics.json`.
7. `tests/test_ml_pipeline.py`.

**Dependencies:** none.

**Deliverables:** dataset CSV, trained artifact, metrics JSON, pipeline tests.

**Completion criteria**
- `python -m ml.generate_dataset` and `python -m ml.train` run cleanly from a fresh virtual environment.
- Running them twice gives identical files/metrics (seeded).
- Test top-1 accuracy ≥ 0.70 and top-3 accuracy ≥ 0.90. If not met, adjust the *generator profiles* (never the thresholds) and record the change in `Memory.md`.
- `pytest` green; `models/metrics.json` includes accuracy, top-3 accuracy, macro-F1 and the CV comparison.

**Suggested commits:** `chore: scaffold project structure and tooling` · `feat(ml): add condition profiles and dataset generator` · `feat(ml): train and evaluate candidate models` · `test(ml): cover dataset generation and training pipeline` · `docs: add Memory.md and phase 1 notes`

---

## Phase 2 — Prediction service and error handling (about 1 h) — done, tag `phase-2`

**Objectives:** Framework-independent logic that turns text into ranked predictions and fails safely.

**Tasks**
1. `app/messages.py` and `app/config.py`.
2. `app/services/symptoms.py`: `parse_symptoms`, `match_symptoms`, `display_name`, `SYMPTOM_ALIASES`, `InvalidInputError`.
3. `app/services/predictor.py`: `ModelBundle`, `Prediction`, `load_model_bundle`, `predict_conditions`, the three exceptions.
4. `tests/test_symptoms.py`, `tests/test_predictor.py`, and the message-literal test.

**Dependencies:** Phase 1 (model artifact and vocabulary).

**Deliverables:** Two service modules, messages/config, passing unit tests.

**Completion criteria**
- Input `"fever, cough"` returns 5 predictions, sorted, each confidence in [0, 1].
- Empty or whitespace input raises `InvalidInputError` with exactly `Please enter at least one symptom`.
- All-unrecognised input raises `NoRecognizedSymptomsError`; a missing model path raises `ModelUnavailableError`.
- Every alias maps to a key that exists in the model vocabulary (tested).
- Services contain no Flask imports.

**Suggested commits:** `feat: add user-facing messages and configuration` · `feat(services): parse and match symptom input` · `feat(services): add predictor with typed errors` · `test: cover symptom parsing and prediction paths`

---

## Phase 3 — Flask app: form, validation and results page (about 1 h 15 min) — done, tag `phase-3`

**Objectives:** A working, secure, good-looking UI for the Must and first Should requirements.

**Tasks**
1. `app/__init__.py` (`create_app`, CSRF, model load, headers, error handlers), `run.py`.
2. `app/routes.py`: `GET /`, `POST /predict`, `GET /results`.
3. Templates: `base.html`, `index.html`, `results.html`, `error.html`.
4. `static/css/style.css` and `static/js/symptoms.js` following `Design.md`.
5. Show unrecognised terms, the disclaimer, and the error messages from the matrix.
6. `tests/conftest.py` and `tests/test_routes.py` (validation, results, no-prediction, CSRF).

**Dependencies:** Phase 2.

**Deliverables:** Runnable app (`python run.py`) with form, validation, results page.

**Completion criteria**
- Submitting empty shows exactly `Please enter at least one symptom` (HTTP 400).
- Submitting `fever, cough, headache` shows at least 3 conditions with percentage confidences.
- Submitting `xyzzy` shows exactly `Unable to predict conditions at this time` (HTTP 422).
- With the model path pointed at a missing file, the app still starts and shows the same message (HTTP 503) and logs an error.
- A POST without a CSRF token is rejected.
- Refreshing `/results` does not resubmit the form.
- Layout works at 360 px and 1280 px wide.

**Suggested commits:** `feat(app): add application factory and security headers` · `feat(app): add symptom form with validation` · `feat(app): add results page with confidence bars` · `feat(ui): add styles per design guidelines` · `test(app): cover form, results and error paths`

---

## Phase 4 — Save results and saved-results page (about 45 min) — done, tag `phase-4`

**Objectives:** Persist a result and let the user see it again.

**Tasks**
1. `app/db.py` (`init_db`, `save_result`, `list_results`) and call `init_db` from `create_app`.
2. `POST /results/save` and `GET /saved`; `saved.html`; **Save result** button on the results page.
3. Handle "nothing to save" and database errors.
4. `tests/test_db.py` and route tests for saving.

**Dependencies:** Phase 3 (session holds `last_result`).

**Deliverables:** Working save flow and saved-results page.

**Completion criteria**
- Click **Save result**, then see it at the top of `/saved` with timestamp, symptoms and predictions.
- Saved data comes from the session, not form fields (tested by posting tampered fields).
- Saving with nothing pending redirects home with `There is no result to save. Please check your symptoms first.`
- SQL-injection-style symptom text is stored and shown as harmless text.
- `instance/healthtrack.db` is gitignored.

**Suggested commits:** `feat(db): add SQLite storage for saved results` · `feat(app): add save action and saved results page` · `test: cover persistence and tampered save requests`

---

## Phase 5 — Hardening, documentation and demo (about 1 h 45 min) — code and documents done, tag `phase-5`; recording the demo video and publishing the repository are the human's tasks

**Objectives:** Make the repository reviewer-ready and rehearse the video.

**Tasks**
1. Security pass against `Rules.md` section 5 (headers, cookies, limits, debug flag, no secrets).
2. Fill test gaps; run `ruff` and `pytest` clean.
3. Write `README.md` with: overview, features, tech stack, **setup and run steps**, **how to use with example input and output**, **model overview with dataset description, training process and metrics (stating they are on synthetic data)**, project structure, key decisions and trade-offs, how to run tests, limitations and future work, **AI usage** (from `Memory.md`'s AI usage log), screenshots.
4. Fresh-clone test: clone into a new folder, create a new virtual environment, follow only the README, run the app and the tests.
5. Final consistency pass over all documents; tidy `Memory.md`; ensure the git history reads well.
6. Rehearse and record the demo video (outline below). Publish the repository as **public**.

**Dependencies:** Phases 1 to 4.

**Deliverables:** Public GitHub repo, complete README, demo video (≤ 10 min, ≤ 250 MB, webcam on).

**Completion criteria**
- Every row of the acceptance table in `PRD.md` section 9 passes in the fresh clone.
- README contains run steps, model overview, example input/output, key decisions and AI usage.
- `pytest` and `ruff` clean; `git status` clean; `phase-1` to `phase-5` tags exist.
- The author can answer the Phase 1–5 interview questions without notes.
- Submission completed before **Tue 8 Dec 2026, 12:00 IST** (deadline 6:27 PM IST).

**Suggested commits:** `fix: tighten input limits and cookie settings` · `test: close remaining coverage gaps` · `docs: write README with setup, model and AI usage` · `docs: final consistency pass`

---

## Demo video outline (target 8 minutes; hard limit 10)

Webcam on for the whole recording, screen share the app and editor.

| Time | Content |
|---|---|
| 0:00–0:30 | Introduce yourself and the project; state the stack in one sentence. |
| 0:30–1:15 | Empty submit → show `Please enter at least one symptom`. |
| 1:15–3:00 | Enter `fever, cough, headache` → show at least 3 conditions with confidence → explain what the score means (and its limits). |
| 3:00–3:45 | Click **Save result** → show `/saved`. |
| 3:45–4:30 | Enter `xyzzy` → show `Unable to predict conditions at this time`; mention the model-missing case. |
| 4:30–6:30 | **Code walkthrough (1–2 min each):** `ml/train.py` (why BernoulliNB, CV comparison, metrics) → `predictor.py` (vector → `predict_proba` → top 5) → `routes.py` (validation, session, save). |
| 6:30–7:30 | Run `pytest`; show the README sections and the AI usage section; mention security choices (CSRF, parameterised SQL, limits). |
| 7:30–8:00 | Honest limitations (synthetic data, not medical advice) and what you would do next. |
