"""Application settings: input limits, result size, model location and secrets."""

import logging
import os
import secrets
from pathlib import Path

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

# How many conditions are returned and shown (always at least 3: the model has 10).
TOP_K = 5

# Confidences below this many percent are shown as "<0.1%", never as "0.0%", and
# above the maximum as ">99.9%", never as "100.0%": a model score is never certain.
MIN_DISPLAY_PERCENT = 0.1
MAX_DISPLAY_PERCENT = 99.9

# Input limits (PRD FR-9). They bound the work done on untrusted text.
MAX_INPUT_CHARS = 500
MAX_SYMPTOMS = 20
MAX_SYMPTOM_CHARS = 50

# The largest request body the app reads (Flask's MAX_CONTENT_LENGTH). A real form
# is at most about 5 KB (500 characters can URL-encode to 4.5 KB); 16 KiB leaves
# headroom. A body that declares a bigger Content-Length is refused before it is
# parsed (and a body with no declared size is refused too, see create_app), so the
# 500-character check below is not the only protection against a huge POST.
MAX_REQUEST_BYTES = 16 * 1024

# MODEL_PATH may be absolute or relative to the project root. `or` (not a
# default argument) so that an empty MODEL_PATH= line falls back to the default.
MODEL_PATH = BASE_DIR / (os.environ.get("MODEL_PATH") or "models/model.joblib")

# The SQLite file for saved results; same path rules as MODEL_PATH. The default
# lives in instance/, which is gitignored because it holds symptom data.
DATABASE_PATH = BASE_DIR / (
    os.environ.get("DATABASE_PATH") or "instance/healthtrack.db"
)

# How many saved results the /saved page lists (newest first).
SAVED_RESULTS_LIMIT = 50

# Sent on every response (Rules.md section 5, item 8). The CSP allows only our
# own files, which is why pages use no inline scripts or styles.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}


def get_secret_key() -> str:
    """Return SECRET_KEY from the environment, or a random temporary one.

    There is never a hard-coded secret. Without SECRET_KEY the random key lives
    only as long as the process, so saved sessions stop working on restart.
    """
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    logger.warning(
        "SECRET_KEY is not set; using a random temporary key. "
        "Sessions will not survive a restart. Set SECRET_KEY in the environment."
    )
    return secrets.token_hex(32)
