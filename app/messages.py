"""Every user-facing message string, defined once.

Other modules import these constants; they never retype the text.
"""

from app.config import MAX_SYMPTOMS

# The two messages the assignment specifies exactly (no trailing full stop).
ERR_NO_SYMPTOMS = "Please enter at least one symptom"
ERR_PREDICTION_UNAVAILABLE = "Unable to predict conditions at this time"

ERR_INPUT_TOO_LONG = (
    f"Your input is too long. Please list up to {MAX_SYMPTOMS} short symptoms."
)
ERR_NOTHING_TO_SAVE = "There is no result to save. Please check your symptoms first."
ERR_SAVE_FAILED = "We could not save your result. Please try again."

# Text for the friendly error page (error.html); it never shows internals.
ERR_PAGE_NOT_FOUND = "We could not find that page."
ERR_SERVER = "Something went wrong on our side. Please try again."
ERR_CSRF = "Your session expired or the form was not valid. Please try again."

DISCLAIMER = (
    "HealthTrack AI is a demonstration project, not medical advice. "
    "Please consult a healthcare provider."
)
