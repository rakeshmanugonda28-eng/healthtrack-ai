"""Application settings: input limits, result size and the model file location."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# How many conditions are returned and shown (always at least 3: the model has 10).
TOP_K = 5

# Input limits (PRD FR-9). They bound the work done on untrusted text.
MAX_INPUT_CHARS = 500
MAX_SYMPTOMS = 20
MAX_SYMPTOM_CHARS = 50

# MODEL_PATH may be absolute or relative to the project root. `or` (not a
# default argument) so that an empty MODEL_PATH= line falls back to the default.
MODEL_PATH = BASE_DIR / (os.environ.get("MODEL_PATH") or "models/model.joblib")
