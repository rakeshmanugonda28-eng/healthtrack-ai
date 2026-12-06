# Memory — HealthTrack AI

## Status snapshot
Current phase: 1 (complete, waiting for the human's "go" before Phase 2) | Last updated: 2026-12-06 20:17 | Branch/last commit: main / 1b16c4b test(ml): cover dataset generation and training pipeline (the docs commit that adds this file follows it; see `git log`)
Overall: The ML pipeline works end to end: seeded dataset, three-model comparison, held-out evaluation, committed artifacts and 25 passing tests. Nothing from Phase 2 onward has been started.

## Phase checklist
- [x] Phase 0 Documentation  - [x] Phase 1 Setup, dataset, training  - [ ] Phase 2 Prediction service  - [ ] Phase 3 Flask app  - [ ] Phase 4 Save results  - [ ] Phase 5 Hardening, README, demo

## Completed tasks
- 2026-12-06 Phase 0 documents and `CLAUDE.md` committed; `CLAUDE (1).md` renamed to `CLAUDE.md` (human approved) — verified by `git log` (ce16b0e)
- 2026-12-06 Scaffold: `.gitignore`, `requirements*.txt`, `.env.example`, `pytest.ini`, empty `app/`, `app/services/`, `ml/` packages — verified by `pip check` (no broken requirements) and `ruff check .` (clean)
- 2026-12-06 `ml/profiles.py`, `ml/generate_dataset.py`, `data/symptom_dataset.csv` — verified by running the generator twice (same SHA-256) and by `tests/test_ml_pipeline.py`
- 2026-12-06 `ml/train.py`, `models/model.joblib`, `models/metrics.json` — verified by running `python -m ml.train` repeatedly (same SHA-256 every time) and by the accuracy tests
- 2026-12-06 `tests/test_ml_pipeline.py` (25 tests) — verified by `pytest`: 25 passed
- 2026-12-06 Fresh-environment check: cloned the repo, built a new venv on Python 3.11.2, installed `requirements-dev.txt`, regenerated everything — files were byte-identical to the committed ones and `pytest` passed

## Pending tasks
- Tag `phase-1` on the final Phase 1 commit.
- Human reviews Phase 1 (explanation given in chat) and says "go".
- Phases 2 to 5 as in `Phases.md`.

## Decisions (with why)
- D-001 Pin dependencies to versions that still support Python 3.10 (scikit-learn 1.7.2, pandas 2.3.3, numpy 2.2.6, joblib 1.6.0) — `Rules.md` section 1 says Python 3.10+, and the newest releases need 3.11 or 3.12+ — rejected: pinning the latest releases, which would silently raise the minimum Python to 3.12. Checked on 3.13.7 and 3.11.2; 3.10 itself is not installed here, so it is untested.
- D-002 `requirements.txt` lists only what Phase 1 needs; Flask and Flask-WTF are added in Phase 3 with a justification each — avoids building ahead and unused dependencies.
- D-003 Added a root `pytest.ini` (`pythonpath = .`) so plain `pytest` can import `ml` and `app`; `Architecture.md` section 3 updated — human approved — rejected: using `python -m pytest`, which differs from the documented command.
- D-004 The model artifact has no `trained_at` timestamp — `Architecture.md` section 4.3 showed one, but `Phases.md` requires two runs to give identical files and a timestamp makes every run differ. `Architecture.md` updated in the same commit — rejected: keeping the timestamp.
- D-005 No `Co-Authored-By` trailer in commits — `Rules.md` section 7 says commit messages describe the change, not the tool; AI use is disclosed in the README. Human confirmed. The trailer was removed from the first three local commits (never pushed).
- D-006 The model is fitted on plain NumPy arrays, not DataFrames — so Phase 2 can call `predict_proba` on a bare 0/1 vector with no "missing feature names" warning. The symptom order is stored in the artifact.
- D-007 CSV and JSON are written with explicit `"\n"` line endings — files are byte-identical on Windows and Linux. (Git on Windows may still show LF/CRLF warnings; the stored content is LF.)
- D-008 Model selection uses mean CV accuracy; the comparison loop uses a strict "greater than" so a tie keeps the simpler model — as `Architecture.md` section 4.2 specifies. Unit-tested.
- D-009 (superseded by D-010) Ruff ran with its default rule set because no ruff config file was listed in `Architecture.md`.
- D-010 Added `pyproject.toml` with a `[tool.ruff]` config: line length 88, target `py310`, lint rules E, F, I, UP, B (pycodestyle, pyflakes, import order, modern syntax, likely bugs) — human decision, 2026-12-06; `Architecture.md` section 3 now lists both `pytest.ini` and `pyproject.toml` — rejected: ruff defaults, which do not check import order or modern syntax. Existing code already passed the new rules with no changes. Docstring rules (`D`) are not enabled, so docstrings are still followed by hand.

## Files created / modified
| File | Phase | Purpose / change |
|---|---|---|
| `CLAUDE.md` | 0 | Agent instructions (renamed from `CLAUDE (1).md`) |
| `docs/PRD.md`, `Architecture.md`, `Rules.md`, `Phases.md`, `Design.md` | 0 | Project documentation; `Architecture.md` edited in Phase 1 (structure lists `pytest.ini`; section 4.3 has no timestamp) |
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

## Dependencies (one-line justification each, as `Rules.md` section 2 requires)
- scikit-learn: the models, cross-validation and metrics. pandas: reads and writes the CSV dataset. numpy: seeded random sampling and feature arrays. joblib: saves and loads the model artifact. pytest: tests. ruff: lint and format (dev only).

## Bugs and resolutions
- The `pytest.ini` and `run.py` lines of the `Architecture.md` section 3 tree were fused onto one line by my Phase 1 edit → found while syncing the tree with the tooling files → split into two lines in the "sync architecture" commit.
- Dengue Fever `fever` probability was 0.95, outside the documented core range of 0.6 to 0.9 → found by `test_profiles_follow_documented_ranges` → set to 0.90, regenerated dataset, model and metrics (180fe48). This was a fix to match the documented range, not to reach the accuracy targets (they were already met).

## Verified facts
- `python -m ml.generate_dataset` run twice → same SHA-256 both times (`d1b957cf…`), 2,000 rows (200 per condition).
- `python -m ml.train` → CV mean accuracy BernoulliNB 0.9619, LogisticRegression 0.9556, RandomForest 0.9444 → selected BernoulliNB → test accuracy 0.9675, top-3 accuracy 0.9975, macro-F1 0.9675 (targets: 0.70 and 0.90).
- Re-running generate and train gave the same SHA-256 for the CSV, `model.joblib` and `metrics.json`; a fresh clone on Python 3.11.2 produced byte-identical files to the committed ones.
- `pytest` → 25 passed in about 12 s (Python 3.13.7) and 9.6 s (fresh clone, Python 3.11.2). Limit is 30 s.
- `ruff check .` and `ruff format --check .` → clean.
- `python -m ml.train` takes about 9 s of wall time on this machine once the libraries are cached.
- NOT checked: Python 3.10; Linux or macOS.

## AI usage log (feeds the README "AI usage" section)
| Tool | What it touched | What the human verified or changed |
|---|---|---|
| Claude Code (Claude Sonnet 5.5) | Phase 1: scaffold, `ml/profiles.py`, `ml/generate_dataset.py`, `ml/train.py`, `tests/test_ml_pipeline.py`, `Memory.md`, small `Architecture.md` edits | Human approved the `CLAUDE.md` rename, `pytest.ini` and no commit trailer. Full code review by the human is still to be recorded here after the Phase 1 walkthrough. |

## Next steps
1. Human runs the verification commands from the Phase 1 explanation and reads every Phase 1 file.
2. On "go": Phase 2 (`app/messages.py`, `app/config.py`, `app/services/symptoms.py`, `app/services/predictor.py` and their tests). The predictor must build a plain 2-D 0/1 array in the artifact's `symptoms` order.
3. Phase 3: add Flask and Flask-WTF to `requirements.txt` with pins and a justification here.
4. Observation for the README: the synthetic classes are very separable (about 97% accuracy), so the confidence scores will look high. State clearly that they say nothing about real patients.
