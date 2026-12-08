# HealthTrack AI

A small symptom-checker web app. You type or tick symptoms; a machine-learning model ranks the conditions those symptoms may point to, with a confidence score for each. You can save a result and look at your saved results later.

> **This is a demonstration project, not medical advice.** The model is trained on **synthetic (made-up) data**, so its scores say nothing about real patients. Do not use it to make health decisions. Please consult a healthcare provider.

Built for the AidenAI "Build round": Python, Flask, scikit-learn and SQLite. The project was developed in five documented phases (`phase-1` to `phase-5` git tags) with an AI coding assistant; see [AI usage](#ai-usage) for exactly what that means.

## Screenshots

| Home | Results | Saved results |
|---|---|---|
| ![Home page with the symptom form](docs/screenshots/home.png) | ![Results page for fever, cough, headache](docs/screenshots/results.png) | ![Saved results page](docs/screenshots/saved.png) |

The screenshots were taken with headless Chrome from the real app served over HTTP (the results page is the real output for `fever, cough, headache`).

## Features

- Symptom form: a free-text field (comma-separated) **and** a grid of 26 tick-boxes; both are merged.
- Cleaning and matching: case, spacing, hyphens and underscores are normalised, and a small alias list maps everyday words (for example `tired` becomes `fatigue`).
- Prediction: the five most likely of 10 conditions, each with a confidence shown as a percentage and a bar, the symptoms that were used, and any words that were not recognised.
- Save result and a **Saved results** page (newest first, SQLite file on disk).
- Friendly errors instead of crash pages: empty input, unrecognised symptoms, a missing or broken model, over-long input, oversized requests, a failed save.
- Security basics: CSRF protection, output escaping, parameterised SQL, input and request-size limits, security headers, no secrets in the repository (details [below](#security)).
- A medical disclaimer on every page; markup written for accessibility (labelled inputs, errors with `role="alert"`, bars that also show the number). It has not been tested with a screen reader.

## Tech stack

| Part | Choice |
|---|---|
| Language | Python 3.10 or newer |
| Web | Flask 3.1 (application factory, one blueprint), Jinja2 templates, Flask-WTF for CSRF only |
| ML | scikit-learn (BernoulliNB, chosen by cross-validation), pandas, numpy, joblib |
| Storage | SQLite through the standard-library `sqlite3` |
| Front end | Plain HTML and one CSS file; one small JavaScript file that only highlights ticked chips |
| Quality | pytest (274 tests), ruff (lint and format) |

The stack is deliberately small and fixed; there is no JavaScript framework, no ORM and no extra service.

## Setup and run

You need Python 3.10 or newer and git. Commands are shown for Windows and for macOS/Linux.

**1. Get the code and create a virtual environment**

macOS / Linux:

```bash
git clone https://github.com/rakeshmanugonda28-eng/healthtrack-ai.git
cd healthtrack-ai
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Windows (Command Prompt):

```bat
git clone https://github.com/rakeshmanugonda28-eng/healthtrack-ai.git
cd healthtrack-ai
python -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements-dev.txt
```

Windows (PowerShell): the same, but activate with `.venv\Scripts\Activate.ps1`. If PowerShell refuses to run the script, either use Command Prompt or skip activation and prefix every command with `.venv\Scripts\python -m` (for example `.venv\Scripts\python -m pip install -r requirements-dev.txt`).

`requirements.txt` has the runtime packages only; `requirements-dev.txt` adds pytest and ruff.

**2. Set a secret key** (used to sign the session cookie)

Generate one:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Then set it in the same terminal you will start the app from.

macOS / Linux:

```bash
export SECRET_KEY=paste-the-generated-value-here
```

Windows, Command Prompt (type it on its own line; do not add a trailing space or `&&` on the same line, because cmd would include the space in the value):

```bat
set SECRET_KEY=paste-the-generated-value-here
```

Windows, PowerShell (`set` does **not** create an environment variable in PowerShell, so use this instead):

```powershell
$env:SECRET_KEY = "paste-the-generated-value-here"
```

> **A `.env` file is not loaded automatically.** `.env.example` only documents the variables. The app reads real environment variables and nothing else (there is no `python-dotenv`, by design), so copying `.env.example` to `.env` has no effect unless you load it yourself.
>
> If `SECRET_KEY` is not set the app still starts: it uses a random temporary key and logs a warning. That is fine for a quick look, but saved sessions stop working whenever the app restarts. There is never a hard-coded secret.

Two other optional variables: `DATABASE_PATH` (default `instance/healthtrack.db`) and `MODEL_PATH` (default `models/model.joblib`). Relative paths are relative to the project folder.

**3. Run the app**

```bash
python run.py
```

Open <http://127.0.0.1:5000>. Stop it with Ctrl+C. The first save creates `instance/healthtrack.db` (this folder is git-ignored because it holds symptom data).

If port 5000 is already taken (on macOS the AirPlay Receiver often uses it), start the same app on another port: `flask --app run:flask_app run --port 5001`. Also make sure an earlier copy of the app is stopped: on Windows 11 a second `python run.py` started without any error while the first was still running, and the two shared the port.

`python run.py` uses Flask's development server and is meant for local use only. Debug mode, which exposes an interactive debugger, is off unless you set `FLASK_DEBUG=1`.

**4. (Optional) Rebuild the dataset and the model**

The generated dataset (`data/symptom_dataset.csv`), the trained model (`models/model.joblib`) and its metrics (`models/metrics.json`) are committed, so the app runs without this step. To regenerate them:

```bash
python -m ml.generate_dataset
python -m ml.train
```

Both are seeded (seed 42). On both tested Python versions they reproduce the committed files byte for byte (`git status` stays clean). Training prints the cross-validation comparison and the test metrics.

## How to use it (with example input and output)

1. Open the home page. Type symptoms separated by commas, tick boxes, or both.
2. Press **Check symptoms**. You land on the results page.
3. Press **Save result** to keep it, then open **Saved results** in the header.

**Example 1: input** `fever, cough, headache`

**Output** (the real result of the committed model; see the screenshot above):

| Condition | Confidence |
|---|---|
| Influenza | 38.8% |
| Strep Throat | 31.7% |
| Pneumonia | 23.2% |
| Common Cold | 5.2% |
| Dengue Fever | 0.9% |

Below 0.1% is shown as `<0.1%` and above 99.9% as `>99.9%`, because a model score is never exactly 0 or 1.

**Example 2: empty submit** (nothing typed, nothing ticked). The form is shown again with:

```
Please enter at least one symptom
```

**Example 3: input** `xyzzy` (not a symptom the model knows). The form is shown again with:

```
Unable to predict conditions at this time
```

The same message appears if the model file is missing or cannot be loaded; the app still starts in that case and never shows a stack trace to the user.

## Model overview

> **All numbers in this section come from a synthetic dataset.** They measure how well the model recovers the made-up rules the data was generated from. They say nothing about how it would perform on real people.

**Dataset.** `ml/profiles.py` describes 10 conditions (Common Cold, Influenza, Allergic Rhinitis, Migraine, Gastroenteritis, Strep Throat, Pneumonia, Urinary Tract Infection, Asthma, Dengue Fever) over a vocabulary of 26 symptoms. Each condition has 4 to 6 *core* symptoms (probability 0.6 to 0.9 of appearing), a few *occasional* ones (0.1 to 0.3) and a small background chance (about 0.02) for the rest. These probabilities are illustrative values, not taken from a medical source and not reviewed by a clinician. `ml/generate_dataset.py` samples 200 rows per condition (2,000 in all) with seed 42; a row with no symptom at all is re-sampled.

**Training** (`ml/train.py`):

1. Stratified 80/20 split: 1,600 rows to train, 400 to test.
2. 5-fold cross-validation on the training rows only, for three candidates: BernoulliNB, LogisticRegression and RandomForest.
3. Selection rule: the highest mean CV accuracy wins; a tie goes to the simpler model.
4. The selected model is fitted on the training rows and evaluated **once** on the test rows. The model that is evaluated is the model that ships.

| Model | Mean CV accuracy (5 folds) |
|---|---|
| **BernoulliNB (selected)** | **0.9619 ± 0.0140** |
| LogisticRegression | 0.9556 ± 0.0107 |
| RandomForest | 0.9444 ± 0.0105 |

Test set (400 rows, synthetic): accuracy **0.9675**, top-3 accuracy **0.9975**, macro-F1 **0.9675** (per-condition results are in `models/metrics.json`).

**What these metrics mean.** BernoulliNB had the highest mean CV accuracy, and it is also the simplest of the three. But the three models are within about two points of each other, not much more than the fold-to-fold spread (about one point), so this data cannot separate them with confidence. Because the classes in the synthetic data are well separated by construction, high scores are expected and are not evidence of clinical usefulness.

**How a prediction is made** (`app/services/predictor.py`): the matched symptoms become a 0/1 vector of length 26; `predict_proba` gives one probability per condition; the top 5 are returned, highest first. The model is loaded once at start-up, not per request.

## Project structure

```
healthtrack-ai/
├── README.md  CLAUDE.md
├── requirements.txt           # runtime dependencies (direct ones pinned)
├── requirements-dev.txt       # adds pytest and ruff
├── .env.example               # documents SECRET_KEY, DATABASE_PATH, MODEL_PATH (not loaded automatically)
├── pytest.ini  pyproject.toml # test path; ruff settings
├── .gitattributes             # checks the generated CSV and metrics.json out with LF line endings
├── run.py                     # python run.py
├── app/
│   ├── __init__.py            # create_app(): config, CSRF, model load, headers, error pages
│   ├── config.py              # limits and settings; SECRET_KEY, paths from the environment
│   ├── messages.py            # every user-facing message, defined once
│   ├── routes.py              # the five routes
│   ├── db.py                  # SQLite: init_db, save_result, list_results
│   ├── services/symptoms.py   # parse, clean, validate, match
│   ├── services/predictor.py  # load the model, predict top 5
│   ├── templates/             # base, index, results, saved, error, _conditions macro
│   └── static/                # style.css, symptoms.js
├── ml/
│   ├── profiles.py            # the 10 condition profiles (mock knowledge)
│   ├── generate_dataset.py    # seeded dataset generator
│   └── train.py               # compare models, evaluate, save artifact and metrics
├── data/symptom_dataset.csv   # generated, committed
├── models/                    # model.joblib and metrics.json, committed
├── instance/                  # runtime SQLite file (git-ignored)
├── tests/                     # 274 tests across 7 files
└── docs/                      # PRD, Architecture, Design, Rules, Phases, Memory, screenshots
```

| Route | Purpose |
|---|---|
| `GET /` | Symptom form |
| `POST /predict` | Validate, predict, redirect to `/results` (400, 422 or 503 on failure) |
| `GET /results` | Show the pending result (survives a refresh) |
| `POST /results/save` | Save the pending result to SQLite, redirect to `/saved` |
| `GET /saved` | List saved results, newest first (up to 50) |

The `docs/` folder is the design record: [PRD](docs/PRD.md) (requirements and acceptance checks), [Architecture](docs/Architecture.md), [Design](docs/Design.md) (UI), [Rules](docs/Rules.md), [Phases](docs/Phases.md) and [Memory](docs/Memory.md) (progress log, every decision with its reason, and the AI usage log).

## Key decisions and trade-offs

The full list, with reasons, is in [docs/Memory.md](docs/Memory.md) (decisions D-001 onward). The ones that shape the project:

| Decision | Why | Trade-off |
|---|---|---|
| Synthetic data from hand-written profiles | No real patient data is needed or appropriate for a demo; the pipeline stays reproducible | Metrics are only about the generator; see Limitations |
| BernoulliNB, picked by cross-validation | Symptoms are present/absent flags, so it fits; it is simple, fast and explainable; the more complex models did not beat it | Assumes symptoms are independent, tends to extreme scores |
| Layered code: routes, then services, then data | Each part can be tested alone; routes stay thin | A little more structure than a one-file app |
| The pending result lives in Flask's signed session cookie; save reads only the session | The browser can never choose what gets stored (a tampered form cannot change the saved data); no server-side session store is needed | The cookie is signed but not encrypted, so the user's own browser can read it; two truly simultaneous saves can both succeed |
| `<progress>` bars, no inline styles or scripts | A strict Content-Security-Policy (`default-src 'self'`) blocks inline code | Native bars are styled by CSS only |
| All message text in `app/messages.py` | One source of truth; tests import the constants | A new message means one more constant |
| Database failure at start-up stops the app; a missing model does not | An app whose saves cannot work should not look healthy; a missing model can be reported to the user per request | Two different failure modes to explain |
| Request bodies limited to 16 KiB; bodies with no declared size are refused | A real form is at most about 5 KB; the 500-character check alone does not stop a huge POST | A client that uploads in chunks gets a 413 (browsers never send forms that way) |
| Dependencies: direct ones pinned exactly, transitive ones left to pip | Reproducible choices for what we use directly; no hand-maintained lock file | Transitive versions can differ between installs (see Tested environment) |
| Versions chosen to still support Python 3.10 | The rules say Python 3.10+; the newest releases need 3.11 or 3.12 | Not the latest releases; 3.10 itself is untested here |

## Security

Checked against `docs/Rules.md` section 5 in Phase 5, with tests in `tests/test_security.py` and `tests/test_routes.py`:

- **CSRF:** every POST form carries a token; a POST without a valid token gets a friendly 400.
- **Escaping:** Jinja2 auto-escaping stays on; no `|safe` or `Markup` anywhere (a test scans for them).
- **SQL:** parameterised statements only; a test inspects the code and fails if SQL is built from strings.
- **Limits:** at most 500 characters of input, 20 symptoms, 50 characters per symptom, and 16 KiB per request (`MAX_CONTENT_LENGTH`). An oversized request gets a friendly 413 before the form is parsed, and a request body with no declared size (chunked) is refused too.
- **Secrets:** `SECRET_KEY` comes from the environment; `.env` and `instance/` are git-ignored; a test scans the code for secret-looking literals.
- **Cookies and headers:** the session cookie is `HttpOnly` and `SameSite=Lax`; every response, including errors and static files, carries `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy`.
- **Debug:** off unless `FLASK_DEBUG=1`.
- **Files:** no upload feature; the only pickled file loaded is the model path from configuration, and only by the predictor. Only load model files you generated yourself, because loading a pickle can run code.
- **Privacy:** no names, emails or accounts; symptom content is never written to the logs (only counts and ids), and a test checks a full visit for it.
- **Dependencies:** all direct requirements are pinned to exact versions.

## Running the tests

```bash
pytest
ruff check .
ruff format --check .
```

The 274 tests run offline in a few seconds and use a temporary database, never `instance/healthtrack.db`. They cover the dataset and training pipeline, symptom parsing, the predictor, the database layer, every route (including tampered forms and failures), and the security rules above. The five acceptance checks in [docs/PRD.md](docs/PRD.md) section 9 map to tests in `tests/test_routes.py` and `tests/test_predictor.py`.

## Tested environment

| | |
|---|---|
| Python | **3.13.7** and **3.11.2**, on Windows 11 |
| Fresh-clone test | A new clone, a new virtual environment and only the steps in this README, on each Python: `pip install -r requirements-dev.txt`, regenerate the dataset and model (identical to the committed files), `pytest` (274 passed), `ruff check .` and `ruff format --check .` (clean), and the acceptance checks of [docs/PRD.md](docs/PRD.md) section 9 against the running app over HTTP (all passed) |

Runtime packages as installed by `pip install -r requirements.txt` on those two Pythons. Only the first six are pinned by this repository; the rest are installed by pip as dependencies of those and are **not** pinned, so a later install may pick newer versions.

| Package | Version | Pinned here? |
|---|---|---|
| Flask | 3.1.3 | yes |
| Flask-WTF | 1.3.0 | yes |
| scikit-learn | 1.7.2 | yes |
| pandas | 2.3.3 | yes |
| numpy | 2.2.6 | yes |
| joblib | 1.6.0 | yes |
| Werkzeug | 3.1.9 | no |
| Jinja2 | 3.1.6 | no |
| itsdangerous | 2.2.0 | no |
| click | 8.5.1 | no |
| blinker | 1.9.0 | no |
| MarkupSafe | 3.0.4 | no |
| WTForms | 3.3.2 | no |
| scipy | 1.18.1 on Python 3.13.7, 1.17.1 on Python 3.11.2 | no |
| threadpoolctl | 3.8.0 | no |
| cloudpickle | 3.1.3 | no |
| python-dateutil | 4.0.0 | no |
| pytz | 2026.6 | no |
| tzdata | 2026.6 | no |

Development tools (`requirements-dev.txt`): pytest 9.2.0 and ruff 0.17.6.

**Not tested:** Python 3.10 (the pins are chosen to support it, but it was never run), macOS and Linux, and any browser other than headless Chrome. See Limitations.

## Limitations

- **Synthetic data, so the metrics are not real-world accuracy.** The 96.75% test accuracy is the model recovering rules that the generator wrote down, on data from the same generator. The conditions' symptom probabilities are illustrative, there is no age, sex, duration, severity or history, and only 26 symptoms exist. The scores must not be read as the chance that a person has a condition.
- **Equal class priors.** The dataset has exactly 200 rows per condition, so the model starts from a prior of exactly 0.1 for each of the 10 conditions: before any symptom is entered, Migraine and Pneumonia are treated as equally likely. Real conditions are far from equally common, so real-world probabilities would differ a lot.
- **Over-confident scores.** BernoulliNB multiplies per-symptom evidence as if symptoms were independent, which pushes scores toward 0 and 1. On the 400 synthetic test rows, 86.5% of predictions had a top confidence of at least 0.9, 68.5% at least 0.99 and 43.5% at least 0.999. High confidence was usually right here (99.1% accuracy at 0.9 and above) only because the synthetic classes are so separable; the 13 wrong predictions still averaged 0.698 top confidence, and 3 of them were at 0.9 or above (the highest was 0.98). The model also treats an unticked symptom as evidence that the symptom is absent, so entering a single symptom is a strong claim that the other 25 are absent. The scores are not calibrated probabilities.
- **Saved results are visible to everyone.** There are no accounts. `/saved` lists every saved result in the one SQLite file to anyone who can reach the app, and there is no delete button. Only run it locally, and do not expose it to a network. The symptoms are stored; no names or other identifiers are.
- **Duplicate saves from two simultaneous requests.** After a successful save the pending result is removed from the session, so a repeated click, a back-button resubmit or a refresh-and-resend saves nothing new. But the session is a cookie: two requests that are truly simultaneous (for example two tabs submitting at the same moment) both carry the old cookie, and both save. This was reproduced: two rows. Closing the gap needs a server-side token and a UNIQUE column in the database.
- **Browsers and Python versions not tested.** Layout was checked only in headless Chrome at 360, 768 and 1280 px wide; Firefox, Safari, real phones, screen readers and a full keyboard-only pass were not tried. Python 3.13.7 and 3.11.2 on Windows 11 were run; Python 3.10, macOS and Linux were not.
- **Development server only.** `python run.py` is Flask's development server. There is no HTTPS, so the session cookie has no `Secure` flag (the app is meant for plain-HTTP localhost). A real deployment behind HTTPS would also need Flask's `SESSION_COOKIE_SECURE` turned on, which is not wired up here. There is no rate limiting.
- **Oversized or chunked uploads.** Requests over 16 KiB, and request bodies that do not declare their size, are refused with HTTP 413. On the development server some clients may see a dropped connection rather than the error page, because the server answers before reading the whole body.
- **Small scope.** English only; unrecognised words are ignored (and listed); the saved list shows the newest 50; one fixed vocabulary.

**Future work.** Real, licensed clinical data with calibrated probabilities (for example calibration on a held-out set) and priors that reflect real prevalence; more symptoms with severity and duration; accounts with per-user saved results and delete; the server-side double-submit guard; a production WSGI server behind HTTPS with the `Secure` cookie flag and rate limiting; continuous integration running `ruff` and `pytest` on Python 3.10 to 3.13; and testing in more browsers.

## AI usage
## AI POLICY

I Manugonda Rakesh designed the project plan, development phases, and overall implementation approach. I independently made the key technical decisions, including the idea of training and evaluating three different machine learning models and selecting the best-performing model for the final application.

I also designed and implemented the spelling correction functionality. For example, when a user enters a misspelled symptom such as `codd` instead of `cold` or `fevar` instead of `fever`, the application automatically recognizes and corrects the input before processing it for prediction. This functionality was an improvement I identified and added to make the application more user-friendly and robust.

Claude Code (Claude Sonnet 5.5) was used as an AI coding assistant to help implement the project phase by phase based on my plan and technical decisions. It assisted with writing and refining code, tests, and documentation, including parts of this README.

After Phase 5, I requested a shorter version of `ml/train.py` with numbered steps to improve readability. The draft was generated with assistance from the Claude chat assistant and applied through Claude Code. The saved model and metrics files remained byte-identical to their previous versions.

The AI usage details and development history are documented in [docs/Memory.md](docs/Memory.md).


| Phase | What the AI wrote | What I decided, approved or asked for |
|---|---|---|
| 1 | Project scaffold, dataset generator, model training and evaluation, pipeline tests | Approved renaming the instructions file to `CLAUDE.md`, adding `pytest.ini` and leaving commit trailers out; had the Phase 1 results re-run before approving Phase 2 |
| 2 | Settings, messages, symptom parsing, predictor, four test files, `pyproject.toml` | Specified the ruff configuration and the three demo inputs |
| 3 | The Flask app, templates, CSS, JavaScript, `run.py`, route tests, doc updates | Approved Flask and Flask-WTF only; specified the `<0.1%` rule, the `SECRET_KEY` handling and the rule that messages come only from `messages.py` |
| 4 | SQLite storage, save and saved-results routes and templates, database and route tests | Asked for the cookie-flag and CSRF-message checks, the `>99.9%` rule, the Saved results link, removing the pending result after a save, and handling a failed database write |
| 5 | Security tests, the request-size limit, extra tests, screenshots, this README, the consistency pass | Specified the request-size limit, the pinning policy, the README contents and Limitations, and the fresh-clone test |

**Limits of the AI's work:** the condition profiles are illustrative numbers the AI chose; they are not medical knowledge and were not checked by a clinician. The AI worked within the fixed stack in `docs/Rules.md` and asked before adding a dependency (Flask and Flask-WTF were approved in Phase 3).

**How the AI's work was checked**, beyond reading it: `ruff` and `pytest` after every task; deliberately breaking the code in a scratch copy to confirm that a test fails (mutation checks, for example 30 breakages of the Phase 4 code, 22 of Phase 3 and 27 of the Phase 5 security rules; in Phase 4 the first run let three survive, so tests were strengthened and re-run); probing the real running server with `curl` (for example, this found that an oversized chunked upload slipped past the size limit, which was then fixed); measuring the model's confidence behaviour for the Limitations; and a fresh-clone test following only this README. Every phase ended with a plain-language explanation of what was built and why, to be read before moving on.

AI makes mistakes, and some were made and caught along the way (for example a model profile outside its documented range, a test assertion that could never fail, and an invalid first attempt at measuring layout). They are recorded under "Bugs and resolutions" in `docs/Memory.md`.

## Documentation

[PRD](docs/PRD.md) · [Architecture](docs/Architecture.md) · [Design](docs/Design.md) · [Rules](docs/Rules.md) · [Phases](docs/Phases.md) · [Memory (progress, decisions, AI log)](docs/Memory.md)
