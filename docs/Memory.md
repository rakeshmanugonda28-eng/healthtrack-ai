# Memory — HealthTrack AI

## Status snapshot
Current phase: 2 (complete, waiting for the human's "go" before Phase 3) | Last updated: 2026-12-06 20:38 | Branch/last commit: main / 53b9168 test: cover symptom parsing and prediction paths (the docs commit that updates this file follows it; see `git log`)
Overall: Text can now be turned into ranked condition predictions by framework-independent services with typed errors; 98 tests pass. No Flask code exists yet.

## Phase checklist
- [x] Phase 0 Documentation  - [x] Phase 1 Setup, dataset, training  - [x] Phase 2 Prediction service  - [ ] Phase 3 Flask app  - [ ] Phase 4 Save results  - [ ] Phase 5 Hardening, README, demo

## Completed tasks
- 2026-12-06 Phase 0 documents and `CLAUDE.md` committed; `CLAUDE (1).md` renamed to `CLAUDE.md` (human approved) — verified by `git log` (ce16b0e)
- 2026-12-06 Phase 1 scaffold, dataset generator, training pipeline, 25 pipeline tests, tag `phase-1` — see Verified facts
- 2026-12-06 Phase 1 re-verified at the human's request before Phase 2: generate + train left `git status` clean, `pytest` 25 passed, results matched the report
- 2026-12-06 `pyproject.toml` with the ruff config (e23cfcf) and `Architecture.md` section 3 synced with the tooling files (c3875b2) — verified by `ruff check .` and `ruff format --check .`: clean with no code changes
- 2026-12-06 `app/config.py`, `app/messages.py` (917e0d8) — verified by importing them and printing the five messages; `MODEL_PATH` honours an absolute env value, a relative one, and an empty one
- 2026-12-06 `app/services/symptoms.py` (f3b14bf) — verified by a smoke test of the edge cases and by `tests/test_symptoms.py`
- 2026-12-06 `app/services/predictor.py` (7a33d8a) — verified by the real-model demo below and by `tests/test_predictor.py`
- 2026-12-06 `tests/conftest.py`, `test_messages.py`, `test_symptoms.py`, `test_predictor.py` (53b9168) — verified by `pytest`: 98 passed
- 2026-12-06 Mutation check in a scratch clone: 14 deliberate breakages of the Phase 2 code (limits, dedupe, aliases, sort order, top_k, clamp, class check, logging, both message literals) — every one made at least one test fail

## Pending tasks
- Tag `phase-2` on the final Phase 2 commit.
- Human reviews Phase 2 (explanation given in chat) and says "go".
- Phases 3 to 5 as in `Phases.md`.

## Decisions (with why)
- D-001 Pin dependencies to versions that still support Python 3.10 (scikit-learn 1.7.2, pandas 2.3.3, numpy 2.2.6, joblib 1.6.0) — `Rules.md` section 1 says Python 3.10+, and the newest releases need 3.11 or 3.12+ — rejected: pinning the latest releases, which would silently raise the minimum Python to 3.12. Checked on 3.13.7 and 3.11.2; 3.10 itself is not installed here, so it is untested.
- D-002 `requirements.txt` lists only what the current phase needs; Flask and Flask-WTF are added in Phase 3 with a justification each — avoids building ahead and unused dependencies.
- D-003 Added a root `pytest.ini` (`pythonpath = .`) so plain `pytest` can import `ml` and `app`; `Architecture.md` section 3 updated — human approved — rejected: using `python -m pytest`, which differs from the documented command.
- D-004 The model artifact has no `trained_at` timestamp — `Architecture.md` section 4.3 showed one, but `Phases.md` requires two runs to give identical files and a timestamp makes every run differ. `Architecture.md` updated in the same commit — rejected: keeping the timestamp.
- D-005 No `Co-Authored-By` trailer in commits — `Rules.md` section 7 says commit messages describe the change, not the tool; AI use is disclosed in the README. Human confirmed. The trailer was removed from the first three local commits (never pushed).
- D-006 The model is fitted on plain NumPy arrays, not DataFrames — so the predictor can call `predict_proba` on a bare 0/1 vector with no "missing feature names" warning. The symptom order is stored in the artifact.
- D-007 CSV and JSON are written with explicit `"\n"` line endings — files are byte-identical on Windows and Linux. (Git on Windows may still show LF/CRLF warnings; the stored content is LF.)
- D-008 Model selection uses mean CV accuracy; the comparison loop uses a strict "greater than" so a tie keeps the simpler model — as `Architecture.md` section 4.2 specifies. Unit-tested.
- D-009 (superseded by D-010) Ruff ran with its default rule set because no ruff config file was listed in `Architecture.md`.
- D-010 Added `pyproject.toml` with a `[tool.ruff]` config: line length 88, target `py310`, lint rules E, F, I, UP, B (pycodestyle, pyflakes, import order, modern syntax, likely bugs) — human decision, 2026-12-06; `Architecture.md` section 3 now lists both `pytest.ini` and `pyproject.toml` — rejected: ruff defaults, which do not check import order or modern syntax. Docstring rules (`D`) are not enabled, so docstrings are still followed by hand.
- D-011 `app/config.py` holds only the settings Phase 2 uses: `TOP_K`, the three input limits and `MODEL_PATH` (absolute, or relative to the project root; an empty `MODEL_PATH=` falls back to the default). `SECRET_KEY` is added in Phase 3 and `DATABASE_PATH` in Phase 4, when something first reads them — avoids building ahead.
- D-012 `app/messages.py` defines all five messages from `Architecture.md` section 9 now. `ERR_INPUT_TOO_LONG` is built from `MAX_SYMPTOMS`, so the text and the limit cannot drift apart; a test pins the exact text "…up to 20 short symptoms.".
- D-013 Input limits in `parse_symptoms`: the 500-character total counts the typed text plus the ticked-box values and is checked before any cleaning (a tampered checkbox value cannot bypass it); the 20-symptom limit counts distinct symptoms (typing "fever" 30 times is fine); the 50-character limit applies to each cleaned symptom — rejected: counting typed text only, which would let a forged form field carry unlimited text.
- D-014 Only `InvalidInputError` carries user-facing text (`.message`, from `messages.py`). The predictor exceptions carry technical text; the route will map them to `ERR_PREDICTION_UNAVAILABLE`. Model failures are logged once, in the service, at ERROR with the stack trace; "no recognised symptoms" is logged at INFO with a count only (symptom text is never logged — tested).
- D-015 Added `tests/test_messages.py` (not in the original `Architecture.md` tree, which is now updated). It is the one place the two assignment messages appear as literals, and it also scans `app/` to make sure no other file retypes them. `tests/conftest.py` was created now (Architecture lists it for Phase 3 work) because the Phase 2 tests need the real-model fixture; Phase 3 will add app fixtures to it.
- D-016 `rank_predictions` clamps each confidence into [0, 1] (float rounding can push a probability a hair outside) and breaks ties in model order (stable sort), so results are deterministic.

## Files created / modified
| File | Phase | Purpose / change |
|---|---|---|
| `CLAUDE.md` | 0 | Agent instructions (renamed from `CLAUDE (1).md`) |
| `docs/PRD.md`, `Architecture.md`, `Rules.md`, `Phases.md`, `Design.md` | 0 | Project documentation; `Architecture.md` edited in Phases 1 and 2 (tooling files, no timestamp in the artifact, `test_messages.py`, parsing and predictor details) |
| `docs/Memory.md` | 1 | This file |
| `.gitignore`, `.env.example` | 1 | Ignore rules; environment variable template with no real values |
| `requirements.txt`, `requirements-dev.txt` | 1 | Pinned runtime and dev dependencies |
| `pytest.ini` | 1 | Puts the repo root on `sys.path` |
| `pyproject.toml` | 2 | Ruff configuration (D-010) |
| `app/__init__.py`, `app/services/__init__.py`, `ml/__init__.py` | 1 | Empty packages with a one-line docstring |
| `ml/profiles.py` | 1 | 26-symptom vocabulary and illustrative probabilities for 10 conditions |
| `ml/generate_dataset.py` | 1 | Seeded generator; writes `data/symptom_dataset.csv` |
| `ml/train.py` | 1 | Split, cross-validation, selection, evaluation, saves artifacts |
| `data/symptom_dataset.csv` | 1 | Generated, 2,000 rows, committed |
| `models/model.joblib`, `models/metrics.json` | 1 | Trained artifact and evaluation results, committed |
| `tests/test_ml_pipeline.py` | 1 | 25 tests for profiles, dataset and training |
| `app/config.py` | 2 | Input limits, `TOP_K`, `MODEL_PATH` |
| `app/messages.py` | 2 | The five user-facing messages |
| `app/services/symptoms.py` | 2 | `parse_symptoms`, `match_symptoms`, `normalize_term`, `display_name`, `SYMPTOM_ALIASES` (82 aliases, covering all 26 symptoms), `InvalidInputError`, `MatchResult` |
| `app/services/predictor.py` | 2 | `load_model_bundle`, `predict_conditions`, `build_vector`, `rank_predictions`, `ModelBundle`, `Prediction`, the three typed errors |
| `tests/conftest.py` | 2 | Session fixture: the real committed model |
| `tests/test_messages.py` | 2 | 5 tests: exact message literals, no retyped copies in `app/` |
| `tests/test_symptoms.py` | 2 | 39 tests: parsing, limits, matching, aliases, display names |
| `tests/test_predictor.py` | 2 | 29 tests: ranking, confidences, failure paths, model loading, logging, no Flask import |

## Dependencies (one-line justification each, as `Rules.md` section 2 requires)
- scikit-learn: the models, cross-validation and metrics. pandas: reads and writes the CSV dataset. numpy: seeded random sampling and feature arrays. joblib: saves and loads the model artifact. pytest: tests. ruff: lint and format (dev only).
- Phase 2 added no new dependency.

## Bugs and resolutions
- The `pytest.ini` and `run.py` lines of the `Architecture.md` section 3 tree were fused onto one line by my Phase 1 edit → found while syncing the tree with the tooling files → split into two lines in the "sync architecture" commit (c3875b2).
- Dengue Fever `fever` probability was 0.95, outside the documented core range of 0.6 to 0.9 → found by `test_profiles_follow_documented_ranges` → set to 0.90, regenerated dataset, model and metrics (180fe48). This was a fix to match the documented range, not to reach the accuracy targets (they were already met).

## Verified facts
- Phase 1: `python -m ml.generate_dataset` and `python -m ml.train` are reproducible (same SHA-256 on repeated runs; byte-identical in a fresh clone on Python 3.11.2). Selected BernoulliNB; CV mean accuracy 0.9619 / 0.9556 / 0.9444 (BernoulliNB / LogisticRegression / RandomForest); test accuracy 0.9675, top-3 0.9975, macro-F1 0.9675.
- `pytest` → 98 passed in 6.1 s (Python 3.13.7) and 5.2 s (scratch clone, Python 3.11.2). Limit is 30 s.
- `ruff check .` and `ruff format --check .` → clean under the new config (E, F, I, UP, B; line length 88).
- Real model, via parse → match → predict (top 5, confidence):
  - "fever, cough": Pneumonia 0.6249, Strep Throat 0.1416, Influenza 0.1140, Common Cold 0.1102, Asthma 0.0047 (sum 0.9955)
  - "burning_urination": Urinary Tract Infection 0.9710, Migraine 0.0090, Strep Throat 0.0071, Common Cold 0.0049, Allergic Rhinitis 0.0046 (sum 0.9966)
  - "headache, light_sensitivity": Migraine 0.9984, Strep Throat 0.0009, Common Cold 0.0004, Allergic Rhinitis 0.0002, Influenza 0.0001 (sum 0.9999)
- Observation, not a bug: BernoulliNB treats a symptom that was not entered as evidence that it is absent. That is why "fever, cough" ranks Pneumonia (62.5%) above Influenza (11.4%): flu also expects body ache, fatigue and chills, which were not entered. Single-symptom inputs can give very high confidence (97% for "burning_urination") because the synthetic classes are so separable.
- NOT checked: Python 3.10; Linux or macOS; any HTTP behaviour (Phase 3).

## AI usage log (feeds the README "AI usage" section)
| Tool | What it touched | What the human verified or changed |
|---|---|---|
| Claude Code (Claude Sonnet 5.5) | Phase 1: scaffold, `ml/profiles.py`, `ml/generate_dataset.py`, `ml/train.py`, `tests/test_ml_pipeline.py`, `Memory.md`, small `Architecture.md` edits | Human approved the `CLAUDE.md` rename, `pytest.ini` and no commit trailer, and had the Phase 1 results re-run before approving Phase 2. |
| Claude Code (Claude Sonnet 5.5) | Phase 2: `app/config.py`, `app/messages.py`, `app/services/symptoms.py`, `app/services/predictor.py`, four test files, `pyproject.toml`, `Architecture.md` and `Memory.md` updates | Human specified the ruff configuration and the three demo inputs. Full code review by the human is still to be recorded here after the Phase 2 walkthrough. |

## Next steps
1. Human runs the verification commands from the Phase 2 explanation and reads every Phase 2 file.
2. On "go": Phase 3 (application factory, security headers, routes, templates, CSS and JS per `Design.md`, route tests). Add Flask and Flask-WTF to `requirements.txt` with pins and a justification here; add `SECRET_KEY` to `app/config.py`.
3. Phase 3 route layer must: call `parse_symptoms` → `match_symptoms` → `predict_conditions`; map `InvalidInputError` to its `.message` (400), `NoRecognizedSymptomsError` to `ERR_PREDICTION_UNAVAILABLE` (422), `ModelUnavailableError`/`PredictionError` to `ERR_PREDICTION_UNAVAILABLE` (503); show the symptoms used via `display_name` and list unrecognised terms as typed (they are escaped by Jinja).
4. Observation for the README: the synthetic classes are very separable (about 97% accuracy), so the confidence scores look high, and not entering a symptom counts as evidence against it. State clearly that the scores say nothing about real patients.
