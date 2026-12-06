# Architecture — HealthTrack AI

This document describes **how** the application works internally. It must stay consistent with `PRD.md`, `Rules.md`, `Phases.md` and `Design.md`. If implementation needs to deviate, update this file in the same commit.

## 1. Overview

A small **server-rendered Flask application** with three layers and one offline ML pipeline.

```
                     OFFLINE (run once, outputs are committed)
 ┌──────────────────────────────────────────────────────────────────────┐
 │ ml/profiles.py ─► ml/generate_dataset.py ─► data/symptom_dataset.csv │
 │                                                    │                 │
 │                                              ml/train.py             │
 │                                                    │                 │
 │                          models/model.joblib   models/metrics.json   │
 └──────────────────────────────────────────────────────────────────────┘
                                   │ loaded once at startup
                                   ▼
 ONLINE
 Browser ──HTTP──► app/routes.py ──► app/services/symptoms.py  (parse, validate, match)
                        │       └──► app/services/predictor.py (model → ranked conditions)
                        │       └──► app/db.py                  (SQLite: save / list)
                        ▼
                  Jinja2 templates (+ one CSS file, one small JS file)
```

- **Presentation layer:** `routes.py` and templates. No business logic.
- **Service layer:** `symptoms.py` (text → clean symptom list) and `predictor.py` (symptom list → predictions). Pure Python, no Flask imports, easy to unit-test.
- **Data layer:** `db.py` (SQLite) and the model artifact.
- **ML pipeline:** the `ml/` package. It never runs inside the web app.

## 2. Technology stack

| Concern | Choice | Why this over alternatives |
|---|---|---|
| Language | Python 3.10+ | Standard for ML; one language for model and web app. |
| Web framework | Flask | Small and readable; a reviewer sees every moving part. FastAPI/Django add concepts the task does not need. |
| ML | scikit-learn | Right-sized for tabular binary features; `predict_proba` gives confidence scores directly. Deep learning would be overkill and hard to defend on 2,000 rows. |
| Data handling | pandas, numpy | CSV loading and metrics. |
| Model persistence | joblib | Standard for scikit-learn objects. |
| Database | SQLite (`sqlite3` standard library) | Zero setup; one table; no ORM needed. |
| Templates | Jinja2 (bundled with Flask) | Auto-escaping gives XSS protection by default. |
| CSRF | Flask-WTF `CSRFProtect` only | One line of protection for every POST form. |
| Tests | pytest | Simple fixtures; Flask test client. |
| Lint/format | ruff (dev only) | One tool for both. |
| Frontend | Plain HTML, one CSS file, one tiny JS file | No build step; works everywhere. |

Dependencies are pinned in `requirements.txt` (runtime) and `requirements-dev.txt` (pytest, ruff).

## 3. Project structure

```
healthtrack-ai/
├── CLAUDE.md                  # Tells Claude Code to read docs/ first
├── README.md                  # Setup, usage, model overview, decisions, limitations, AI usage
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
├── .gitattributes             # LF line endings for the generated CSV and metrics.json (Windows clones)
├── .env.example               # SECRET_KEY, DATABASE_PATH, MODEL_PATH (no real values; not loaded automatically)
├── pytest.ini                 # pythonpath = . so plain `pytest` can import ml and app
├── pyproject.toml             # ruff settings: line length 88, py310, rules E F I UP B
├── run.py                     # Entry point: python run.py
├── docs/
│   ├── PRD.md  Architecture.md  Rules.md  Phases.md  Design.md
│   ├── Memory.md              # Progress, decisions and the AI usage log
│   └── screenshots/           # home.png  results.png  saved.png (shown in the README)
├── app/
│   ├── __init__.py            # create_app(): config, CSRF, model load, headers, error pages
│   ├── config.py              # Settings and limits (TOP_K, MAX_*), read from env
│   ├── messages.py            # All user-facing message strings (single source)
│   ├── routes.py              # Blueprint with all routes
│   ├── db.py                  # SQLite helpers
│   ├── services/
│   │   ├── __init__.py
│   │   ├── symptoms.py        # parse / validate / match
│   │   └── predictor.py       # load model, predict
│   ├── templates/
│   │   ├── base.html  index.html  results.html  saved.html  error.html
│   │   └── _conditions.html   # shared macro: the ranked condition rows
│   └── static/
│       ├── css/style.css
│       └── js/symptoms.js     # optional: highlight selected chips (no inline JS)
├── ml/
│   ├── __init__.py
│   ├── profiles.py            # Condition → symptom probabilities (mock medical knowledge)
│   ├── generate_dataset.py    # Seeded synthetic dataset generator
│   └── train.py               # Compare models, evaluate, save artifact + metrics
├── data/
│   └── symptom_dataset.csv    # Generated, committed
├── models/
│   ├── model.joblib           # Trained artifact, committed
│   └── metrics.json           # Evaluation results, committed
├── instance/                  # Runtime SQLite file (gitignored)
└── tests/
    ├── conftest.py
    ├── test_messages.py
    ├── test_symptoms.py
    ├── test_predictor.py
    ├── test_routes.py
    ├── test_db.py
    ├── test_security.py
    └── test_ml_pipeline.py
```

## 4. Machine learning design

### 4.1 Mock dataset

- **10 conditions:** Common Cold, Influenza, Allergic Rhinitis, Migraine, Gastroenteritis, Strep Throat, Pneumonia, Urinary Tract Infection, Asthma, Dengue Fever.
- **26 symptoms (vocabulary):** fever, cough, sore_throat, runny_nose, sneezing, headache, fatigue, body_ache, chills, nausea, vomiting, diarrhea, abdominal_pain, shortness_of_breath, wheezing, chest_pain, loss_of_appetite, burning_urination, frequent_urination, lower_abdominal_pain, light_sensitivity, itchy_eyes, joint_pain, skin_rash, swollen_lymph_nodes, dizziness.
- **Generation:** `ml/profiles.py` gives each condition 4–6 *core* symptoms (probability 0.6–0.9), a few *occasional* symptoms (0.1–0.3) and a small background noise probability (about 0.02) for all others. `generate_dataset.py` samples 200 rows per condition (2,000 total) with **seed 42**, and re-samples any row that would have zero symptoms.
- **Deliberate overlap** (fever, cough, fatigue, headache appear in several conditions) so the model must weigh evidence and confidence scores are meaningful.
- **Format:** wide binary CSV. One column per symptom (0/1) plus a `condition` column.
- The profiles are **illustrative, not medical facts**. The README says so.

### 4.2 Training and evaluation (`ml/train.py`)

1. Load `data/symptom_dataset.csv`; features = 26 symptom columns, target = `condition`.
2. Stratified **80/20 train/test split**, seed 42.
3. Compare three candidates with **5-fold stratified cross-validation on the training split**: `BernoulliNB` (default), `LogisticRegression`, `RandomForestClassifier`.
4. Select the best by mean CV accuracy. Ties go to the simpler model (BernoulliNB < LogisticRegression < RandomForest).
5. Fit the selected model on the training split. Evaluate once on the held-out test split: **accuracy, top-3 accuracy, macro-F1, per-class report, confusion matrix**.
6. Save `models/model.joblib` and `models/metrics.json`.

The deployed model is the one that was evaluated (not refit on all data), so the reported metrics describe exactly what runs in the app.

**Why BernoulliNB is the expected winner:** symptoms are binary features, the data is small, and the model is fast, probabilistic and easy to explain. The cross-validation comparison is there so the choice is evidence-based, not assumed.

**Targets:** test top-1 accuracy ≥ 0.70 and top-3 accuracy ≥ 0.90. These describe the synthetic data only.

### 4.3 Model artifact

`model.joblib` is a dict:

```python
{
    "model": <fitted estimator with predict_proba>,
    "symptoms": [...26 vocabulary keys in training column order...],
    "conditions": [...class labels as in model.classes_...],
    "metadata": {"model_name": "...", "seed": 42, "n_rows": 2000},
}
```

The metadata deliberately has no timestamp: a wall-clock value would make two identical training runs write different files, which would break the reproducibility requirement (`PRD.md` NFR-2, `Phases.md` Phase 1 criteria). The model is fitted on plain NumPy arrays (not DataFrames), so `predict_proba` takes a bare 2-D 0/1 array in the order of `symptoms`.

Keeping the vocabulary inside the artifact guarantees the app and model never disagree about feature order. Loading uses joblib (pickle), which is safe only for files we produced ourselves; the app never loads user-supplied files.

### 4.4 Confidence score

`confidence = model.predict_proba(vector)[class]`, a value between 0 and 1. The UI shows it as a percentage. It is a relative score from a model trained on synthetic data, not a clinical probability.

## 5. Application components

### 5.1 `app/services/symptoms.py` (pure functions)

| Function | Purpose |
|---|---|
| `normalize_term(term)` → `str` | Lowercase, trim, and turn runs of spaces/hyphens/underscores into one underscore. |
| `parse_symptoms(raw_text, selected)` → `list[str]` | Merge free text and ticked boxes, split on commas, normalise, drop blanks and duplicates (first-seen order). Raises `InvalidInputError` for empty input or exceeded limits. The 500-character limit is checked first, before any cleaning, and counts the typed text plus the ticked-box values; the 20-symptom limit counts distinct symptoms; the 50-character limit applies to each cleaned symptom. |
| `match_symptoms(terms, vocabulary)` → `MatchResult` | Match to vocabulary directly or through `SYMPTOM_ALIASES`. Returns `recognized` (de-duplicated) and `unrecognized`. An alias whose target is not in the vocabulary counts as unrecognised. |
| `display_name(key)` → `str` | `sore_throat` → "Sore throat". |

`InvalidInputError` carries a `.message` taken from `messages.py`.

### 5.2 `app/services/predictor.py` (pure functions + dataclasses)

| Item | Purpose |
|---|---|
| `ModelBundle` | Dataclass: `model`, `symptoms`, `conditions`, `metadata`. |
| `load_model_bundle(path)` → `ModelBundle` | Loads and validates the artifact (expected keys, a `predict_proba` method, and `model.classes_` equal to `conditions`). Raises `ModelUnavailableError` if missing, corrupt or invalid, and logs the failure at ERROR with its stack trace. |
| `predict_conditions(bundle, symptoms, top_k=5)` → `list[Prediction]` | Builds the binary vector (`build_vector`), calls `predict_proba`, returns the top *k* sorted by confidence (`rank_predictions`; ties keep model order; confidences are clamped into 0 to 1). Raises `NoRecognizedSymptomsError` if the vector is all zeros (logged at INFO, count only), and `PredictionError` for any other failure (logged at ERROR). |
| `Prediction` | Frozen dataclass: `condition: str`, `confidence: float`. |
| `PredictionError` | Base exception. `NoRecognizedSymptomsError` and `ModelUnavailableError` extend it. |

### 5.3 `app/db.py`

| Function | Purpose |
|---|---|
| `init_db(db_path)` | Create the `instance/` folder and the table if missing. |
| `save_result(db_path, symptoms, predictions)` → `int` | Insert one snapshot (symptom keys and `{condition, confidence}` items, plus the UTC time) and return its id. |
| `list_results(db_path, limit=SAVED_RESULTS_LIMIT)` → `list[dict]` | Newest first (`ORDER BY id DESC`; ids never tie, unlike second-resolution timestamps). Each dict has `id`, `created_at`, `symptoms` and `predictions` with the JSON already parsed. |
| `StorageError` | Raised by all three when sqlite3 or the file system fails. It carries no user text (the route picks the message) and chains the original error. The failure is logged once, at ERROR with its stack trace, inside `db.py`. |

Each call opens its own short-lived connection that commits on success, rolls back on error and is always closed.

### 5.4 `app/routes.py`

See section 7.

### 5.5 `app/__init__.py`

`create_app(test_config=None)`: load config, set `SECRET_KEY`, enable CSRF, initialise the database (if that fails, `StorageError` stops startup, because an app whose saves cannot work should not look healthy), load the model bundle into `app.extensions["model_bundle"]` (on failure: log the error and store `None`), register the blueprint, add security headers (the values live in `config.SECURITY_HEADERS`) and CSRF, oversized-request (413), unreadable-storage, 404 and 500 handlers. It also sets Flask's `MAX_CONTENT_LENGTH` from `config.MAX_REQUEST_BYTES` and registers, before the CSRF check, a hook that refuses chunked request bodies: they have no `Content-Length` for the limit to check, and Werkzeug would otherwise cut such a body off at the limit and carry on with the cut-off text (measured on the development server). Browsers never send forms that way. `run.py` turns debug mode on only when `FLASK_DEBUG=1`. When the model bundle is `None`, the app still starts: the form renders without the checkbox grid (the vocabulary comes from the model), and any prediction attempt shows `ERR_PREDICTION_UNAVAILABLE` with HTTP 503.

## 6. Database design

One table, no relationships.

```sql
CREATE TABLE IF NOT EXISTS saved_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,      -- UTC, ISO 8601
    symptoms    TEXT NOT NULL,      -- JSON array of symptom keys
    predictions TEXT NOT NULL       -- JSON array of {"condition": str, "confidence": float}
);
```

**Why JSON columns:** a saved result is an immutable snapshot that is only ever displayed whole. It is never filtered or joined by symptom or condition, so normalising it into several tables would add complexity with no benefit.

All queries use `?` placeholders. The database file lives at `instance/healthtrack.db` by default and is gitignored.

## 7. Routes (the application's "API")

| Method | Path | Purpose | Success | Failure |
|---|---|---|---|---|
| GET | `/` | Show the form | 200 | — |
| POST | `/predict` | Validate → match → predict → store pending result in session → redirect | 303 to `/results` | Form re-rendered: 400 (empty/too long), 422 (none recognised), 503 (model unavailable) |
| GET | `/results` | Show the pending result from the session | 200 | 303 to `/` if no pending result |
| POST | `/results/save` | Save the pending result to SQLite, then remove it from the session | 303 to `/saved` | 303 to `/` with `ERR_NOTHING_TO_SAVE` (nothing pending); 500 with the results page and `ERR_SAVE_FAILED` (write failed, result kept) |
| GET | `/saved` | List saved results, newest first | 200 | 500 `error.html` if the database cannot be read |
| — | 404, 500 | Friendly `error.html`, no internals | — | — |

**Why a session instead of hidden form fields:** the saved snapshot must come from the server's own prediction, never from values a user could edit in the browser. The session is a signed cookie holding the small `last_result` object (symptoms and predictions).

**Why post/redirect/get:** refreshing the results page must not resubmit the form.

**Why `last_result` is removed after a save:** a second Save (a repeated click, the back button) then finds nothing pending and gets `ERR_NOTHING_TO_SAVE` instead of storing the same result twice. The limit of this approach: the session is a cookie, so two requests that are truly simultaneous both carry the old cookie and could both save. Closing that gap would need a server-side token and a unique column; it is not implemented.

**Why `flash()` for `ERR_NOTHING_TO_SAVE`:** the message has to survive the redirect to `/`. Flask's `flash()` keeps it in the session until the next page renders it (in `base.html`, as a neutral `role="status"` message).

There are **no external integrations**. The app makes no network calls at runtime.

## 8. Data flow

**Happy path**

1. Browser `POST /predict` with `symptoms_text` and zero or more `symptoms` checkboxes (+ CSRF token).
2. `routes.predict` calls `parse_symptoms` → clean list (or `InvalidInputError`).
3. `match_symptoms` against `bundle.symptoms` → `recognized` / `unrecognized`.
4. `predict_conditions(bundle, recognized)` → top 5 `Prediction`s.
5. Route stores `{symptoms, unrecognized, predictions}` in `session["last_result"]` and redirects to `/results`.
6. `GET /results` renders `results.html`.
7. User clicks **Save result** → `POST /results/save` → `db.save_result` (values from `session["last_result"]`, never from form fields) → remove `last_result` from the session → redirect to `/saved`.

**Error handling matrix**

| Situation | Detected in | User sees | HTTP | Logged |
|---|---|---|---|---|
| No symptoms (empty, spaces, commas) | `parse_symptoms` | `ERR_NO_SYMPTOMS` | 400 | No |
| Over the length or count limits | `parse_symptoms` | `ERR_INPUT_TOO_LONG` | 400 | No |
| Symptoms given, none recognised | `predict_conditions` | `ERR_PREDICTION_UNAVAILABLE` + list of unrecognised terms | 422 | INFO, counts only |
| Model file missing/corrupt, or unexpected exception | `load_model_bundle` / `predict_conditions` | `ERR_PREDICTION_UNAVAILABLE` | 503 | ERROR with stack trace |
| Save clicked with nothing pending (also a repeated click after a successful save) | `routes.save` | `ERR_NOTHING_TO_SAVE`, shown on the home page | 303 | No |
| Database write fails | `db.save_result` raises `StorageError`; `routes.save` catches it | `ERR_SAVE_FAILED` above the results, which stay on screen; the pending result is kept so Save can be pressed again | 500 | ERROR with stack trace (in `db.py`) |
| Database read fails (`/saved`) | `db.list_results` raises `StorageError`; its error handler | `ERR_SERVER` on `error.html` | 500 | ERROR with stack trace (in `db.py`) |
| POST without a valid CSRF token | `CSRFProtect` → `CSRFError` handler | `ERR_CSRF` on `error.html` | 400 | WARNING, no form content |
| Request body larger than `MAX_REQUEST_BYTES`, or a body with no declared size (chunked) | Werkzeug raises `RequestEntityTooLarge` for a too-large `Content-Length`; a `before_request` hook (registered ahead of the CSRF check) raises the same error for a chunked body → its handler | `ERR_INPUT_TOO_LONG` on `error.html` | 413 | WARNING with the declared size (or `None`) only; the body is never parsed |
| Unknown URL / unhandled error | error handlers | `error.html` | 404 / 500 | ERROR for 500 |

## 9. Messages (single source: `app/messages.py`)

| Constant | Text |
|---|---|
| `ERR_NO_SYMPTOMS` | `Please enter at least one symptom` |
| `ERR_PREDICTION_UNAVAILABLE` | `Unable to predict conditions at this time` |
| `ERR_INPUT_TOO_LONG` | `Your input is too long. Please list up to 20 short symptoms.` |
| `ERR_NOTHING_TO_SAVE` | `There is no result to save. Please check your symptoms first.` |
| `ERR_SAVE_FAILED` | `We could not save your result. Please try again.` |
| `ERR_PAGE_NOT_FOUND` | `We could not find that page.` |
| `ERR_SERVER` | `Something went wrong on our side. Please try again.` |
| `ERR_CSRF` | `Your session expired or the form was not valid. Please try again.` |
| `DISCLAIMER` | `HealthTrack AI is a demonstration project, not medical advice. Please consult a healthcare provider.` |

The two assignment messages are also asserted as **string literals** in tests, so a careless edit to the constants cannot silently break the requirement.

## 10. Configuration (`app/config.py`)

| Setting | Source | Default |
|---|---|---|
| `SECRET_KEY` | env var, read by `get_secret_key()` | If unset, a random key is generated at startup and a warning is logged. There is never a hard-coded secret. Environment variables are read from the shell; a `.env` file is not loaded automatically (no `python-dotenv`). |
| `DATABASE_PATH` | env var (absolute, or relative to the project root; an empty value falls back to the default) | `instance/healthtrack.db` |
| `SAVED_RESULTS_LIMIT` | constant | 50 |
| `MIN_DISPLAY_PERCENT`, `MAX_DISPLAY_PERCENT` | constants | 0.1 and 99.9 (the `<0.1%` and `>99.9%` display rules) |
| `MODEL_PATH` | env var | `models/model.joblib` |
| `TOP_K` | constant | 5 |
| `MAX_REQUEST_BYTES` | constant (sets Flask's `MAX_CONTENT_LENGTH`) | 16384 (16 KiB). A real form is at most about 5 KB, because 500 characters of 3-byte text URL-encode to 4.5 KB. |
| `MAX_INPUT_CHARS` | constant | 500 |
| `MAX_SYMPTOMS` | constant | 20 |
| `MAX_SYMPTOM_CHARS` | constant | 50 |

## 11. Security summary

CSRF tokens on every POST, Jinja auto-escaping, parameterised SQL, strict input limits (including a 16 KiB cap on the request body, enforced before any parsing), session-based (not client-trusted) saved data, `HttpOnly` and `SameSite=Lax` cookies, security headers (`Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), debug mode off by default, no health data in logs. Full rules are in `Rules.md` section 5.
