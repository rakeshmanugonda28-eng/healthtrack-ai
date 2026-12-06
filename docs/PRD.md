# PRD — HealthTrack AI (Symptom Checker)

| | |
|---|---|
| Version | 1.0 (documentation phase) |
| Context | AidenAI "Build round" for AI/ML Freshers (0-1), sent via Launchbae |
| Hard deadline | **Tue 8 Dec 2026, 6:27 PM IST** |
| Internal target | Submit by **Tue 8 Dec 2026, 12:00 IST** (about 6.5 h buffer) |
| Estimated effort | About 6 hours of build work |

---

## 1. Project overview and objectives

HealthTrack AI is a fictional health-tech startup focused on improving patient outcomes with AI. This project is its first small product: a **web application where a patient enters symptoms and receives a ranked list of possible health conditions, each with a confidence score**, produced by a machine-learning model trained on a **mock dataset**.

Objectives:

1. Deliver every requirement in section 6, with the exact behaviours and messages the assignment specifies.
2. Demonstrate clean code structure, effective error handling and meaningful commit messages.
3. Document model training and evaluation clearly enough that the author can explain every decision in an interview.
4. Ship a public GitHub repository, a README (with an "AI usage" section) and a short narrated demo video.

## 2. Problem statement

Patients often arrive at an appointment unsure how to describe what they feel, or worried about the wrong thing. They want a quick, plain-language way to understand which conditions their symptoms might point to **before** they see a healthcare provider.

HealthTrack AI gives them that orientation. It is **not** a diagnostic tool and says so on every page.

## 3. Target users

| User | Needs |
|---|---|
| **Primary: patient** (non-technical, possibly on a phone) | Enter symptoms quickly, understand the output, keep a copy of a result. |
| **Secondary: AidenAI reviewer** | Run the app in minutes, verify each requirement, read clean code, and see how the model was trained and evaluated. |

## 4. Scope

**In scope**
- Symptom input form with validation
- ML model trained on a generated mock dataset
- Results page with condition names and confidence scores
- Save results and a list of saved results
- Error handling for failed or impossible predictions
- Tests, README, AI usage disclosure

**Out of scope** (deliberately, to stay within about 6 hours and avoid unneeded attack surface)
- User accounts, login, authentication
- Real patient data, real medical claims, or any claim of diagnostic accuracy
- Deployment or hosting, Docker, CI pipelines
- Dark mode, multiple languages
- A public JSON API (the UI is the interface)
- Free-form natural-language symptom understanding (no LLM calls at runtime)

## 5. Core features

| ID | Feature | Assignment priority |
|---|---|---|
| F1 | Symptom input form (free text + quick-select checkboxes) with validation | **Must** |
| F2 | ML prediction of conditions with confidence scores | **Must** |
| F3 | Results page (at least 3 conditions, scores, save option) | Should |
| F4 | Graceful handling when no prediction can be made | Should |
| F5 | README: how to run, model overview, example input/output | Could |

Supporting features (needed to make the above complete): saved-results page, medical disclaimer on every page, AI usage section in the README.

## 6. Functional requirements

| ID | Requirement | Feature | Priority |
|---|---|---|---|
| FR-1 | The home page shows a form with a free-text field (comma-separated symptoms) and a grid of common-symptom checkboxes. | F1 | Must |
| FR-2 | If the user submits with no symptoms (empty, whitespace only, or only commas, and no box ticked), the form is shown again with the message **`Please enter at least one symptom`**. | F1 | Must |
| FR-3 | Free-text and ticked symptoms are merged, cleaned (case, spacing, hyphens/underscores) and matched to the model's known symptom vocabulary, including a small alias list (e.g. "tired" → fatigue). | F1/F2 | Must |
| FR-4 | A model trained on the mock dataset returns the top 5 conditions, each with a confidence between 0 and 1. | F2 | Must |
| FR-5 | The results page lists at least 3 conditions with confidence shown as a percentage and a bar, the symptoms used, and any symptoms that were not recognised. | F3 | Should |
| FR-6 | The results page has a **Save result** button. Saving stores the symptoms, predictions and timestamp. | F3 | Should |
| FR-7 | A **Saved results** page lists saved results, newest first. | F3 | Should |
| FR-8 | If symptoms were entered but none are recognised, or the model is missing/corrupt/fails, the form is shown again with the message **`Unable to predict conditions at this time`**. No stack trace is ever shown to the user. | F4 | Should |
| FR-9 | Over-long input (more than 500 characters, more than 20 symptoms, or a symptom longer than 50 characters) is rejected with a clear message. A request body over 16 KiB, or with no declared size, is refused with the same message (HTTP 413) before it is parsed. | F1 | Must (security) |
| FR-10 | Every page shows a disclaimer that the tool is a demo and not medical advice. | — | Must (safety) |
| FR-11 | A README documents setup, run steps, model training and evaluation, example input/output, key decisions and AI usage. | F5 | Could |

## 7. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-1 | Performance | A prediction returns in under 500 ms on a normal laptop (model loaded once at startup). |
| NFR-2 | Reproducibility | A reviewer can run the app with at most 5 commands. Dataset generation and training use fixed random seeds and give identical results. |
| NFR-3 | Security | CSRF protection on all POST forms, output escaping, parameterised SQL, input length limits, no secrets in the repo, security headers. See `Rules.md` section 5. |
| NFR-4 | Privacy | No names, emails or IDs are collected. Symptom content is never written to logs. |
| NFR-5 | Reliability | Failures degrade to a friendly message, never a crash page. Errors are logged server-side. |
| NFR-6 | Maintainability | Layered code (routes → services → data), type hints, docstrings, no duplicated logic. |
| NFR-7 | Testability | Core behaviour is covered by automated pytest tests that run offline in under 30 seconds. |
| NFR-8 | Usability/accessibility | Works on mobile and desktop; labelled inputs; errors announced to screen readers; not reliant on colour alone. |
| NFR-9 | Honesty | Evaluation metrics are on synthetic data; the README states they say nothing about real-world accuracy. |

## 8. Decisions on ambiguous points

The assignment leaves a few things open. These are decided now so the agent never has to guess.

| Question | Decision | Why |
|---|---|---|
| How does a user "enter" symptoms? | Free text (comma-separated) **plus** quick-select checkboxes. Both are merged. | A grader can type text; a patient can tap. Both satisfy "enter symptoms". |
| What does "save results" mean? | Store the snapshot in a local SQLite file and show it on `/saved`. | Smallest option that is real persistence and easy to demo. |
| What counts as "cannot make a prediction"? | (a) symptoms entered but none recognised, (b) model file missing or unloadable, (c) any unexpected error during prediction. | These are the real failure modes of this design. |
| Empty input vs. unrecognised input | Empty → `Please enter at least one symptom`. Unrecognised → `Unable to predict conditions at this time`. | Matches the two checks in the assignment exactly. |
| How many conditions are shown? | Top 5 (always at least 3 because the model has 10 classes). | Satisfies "at least three"; keeps the page readable. |
| What is "confidence"? | The model's predicted probability for that condition. It is a relative score, not a clinical probability. | Honest framing; stated in the UI and README. |

## 9. Acceptance criteria (traceability)

Each row is verified by an automated test and shown in the demo video.

| Assignment check | Exact expectation | Requirement | Test file |
|---|---|---|---|
| Submit without symptoms | Message exactly `Please enter at least one symptom` | FR-2 | `tests/test_routes.py` |
| Model returns conditions | List of conditions, each with a confidence score | FR-4 | `tests/test_predictor.py` |
| Results page | At least 3 conditions with confidence scores, plus a save option | FR-5, FR-6 | `tests/test_routes.py` |
| Model cannot predict | Message exactly `Unable to predict conditions at this time` | FR-8 | `tests/test_routes.py`, `tests/test_predictor.py` |
| README | Run steps, model overview, example input and output | FR-11 | Manual checklist in Phase 5 |

Message strings have no trailing full stop and are compared exactly (case-sensitive).

## 10. Success criteria

The project is successful when **all** are true:

- All five acceptance checks above pass in a fresh clone following only the README.
- `pytest` passes with no failures.
- The public GitHub repository has meaningful, phase-by-phase commit history.
- The README contains setup steps, model overview with metrics, example input/output, key decisions and an AI usage section.
- The demo video is at most 10 minutes, shows each requirement working, includes a 1–2 minute code walkthrough, and has the webcam on.
- The author can explain, unprompted, why each technology and design choice was made.
- Submitted before the deadline.

## 11. Deliverables

1. Public GitHub repository (code + README).
2. Screen-share demo video, max 10 min and 250 MB, webcam on.
3. README with run steps, key decisions and an "AI usage" section.

## 12. Scoring map

| Criterion | Weight | Where this project addresses it |
|---|---|---|
| Requirement coverage | 26% | FR-1 to FR-11, acceptance table above |
| Technical explanation | 18% | Decision tables in this PRD and `Architecture.md`; video |
| Code quality and architecture | 16% | `Architecture.md`, `Rules.md` |
| Code walkthrough | 10% | Video section; `Phases.md` demo outline |
| Testing | 9% | `Rules.md` section 6, `tests/` |
| Security and correctness | 7% | `Rules.md` section 5 |
| Documentation and README | 5% | `docs/`, `README.md` |
| Git hygiene | 5% | `Rules.md` section 7 |
| UX and polish | 4% | `Design.md` |

## 13. Risks

| Risk | Mitigation |
|---|---|
| Over-building and missing the deadline | Phases are small; out-of-scope list is firm. |
| Unable to explain AI-written code | The agent explains each phase in plain language (`Rules.md` section 9); the author reviews every file. |
| Model gives implausible or over-confident scores | Compare models by cross-validation; label scores as relative; add a disclaimer. |
| Reviewer cannot run the app | Commit the dataset and trained model; pin dependencies; test the README in a clean virtual environment. |
