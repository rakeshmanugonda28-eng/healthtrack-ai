"""Routes: turn HTTP requests into service calls and render templates.

No business logic lives here; parsing and prediction are in app/services/.
"""

import logging
from dataclasses import asdict
from datetime import datetime, timezone

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.wrappers import Response

from app.config import MAX_DISPLAY_PERCENT, MIN_DISPLAY_PERCENT
from app.db import StorageError, list_results, save_result
from app.messages import (
    ERR_NOTHING_TO_SAVE,
    ERR_PREDICTION_UNAVAILABLE,
    ERR_SAVE_FAILED,
)
from app.services.predictor import (
    ModelBundle,
    NoRecognizedSymptomsError,
    PredictionError,
    predict_conditions,
)
from app.services.symptoms import InvalidInputError, match_symptoms, parse_symptoms

logger = logging.getLogger(__name__)

bp = Blueprint("main", __name__)


@bp.app_template_filter("percent")
def format_percent(confidence: float) -> str:
    """Show a 0-1 confidence as a percentage: '62.4%', '<0.1%' or '>99.9%'."""
    percent = confidence * 100
    if percent < MIN_DISPLAY_PERCENT:
        return f"<{MIN_DISPLAY_PERCENT}%"
    if percent > MAX_DISPLAY_PERCENT:
        return f">{MAX_DISPLAY_PERCENT}%"
    return f"{percent:.1f}%"


@bp.app_template_filter("timestamp")
def format_timestamp(created_at: str) -> str:
    """Show stored ISO 8601 text as '6 Dec 2026, 19:30 UTC' (Design.md section 10)."""
    moment = datetime.fromisoformat(created_at).astimezone(timezone.utc)
    # Built by hand: strftime's day-without-zero flag differs between Windows and Linux.
    return f"{moment.day} {moment:%b %Y, %H:%M} UTC"


def _model_bundle() -> ModelBundle | None:
    """The model loaded at startup, or None if it could not be loaded."""
    return current_app.extensions["model_bundle"]


def _render_form(
    status: int = 200,
    error: str | None = None,
    unrecognized: list[str] | None = None,
) -> tuple[str, int]:
    """Render the form, keeping what the user typed and ticked."""
    bundle = _model_bundle()
    page = render_template(
        "index.html",
        vocabulary=bundle.symptoms if bundle else [],
        error=error,
        unrecognized=unrecognized or [],
        symptoms_text=request.form.get("symptoms_text", ""),
        selected=set(request.form.getlist("symptoms")),
    )
    return page, status


@bp.get("/")
def index() -> tuple[str, int]:
    """Show the symptom form."""
    return _render_form()


@bp.post("/predict")
def predict() -> tuple[str, int] | Response:
    """Validate the form, predict, and redirect to the results page.

    Failures re-render the form: 400 (empty or too long), 422 (no symptom was
    recognised) and 503 (the model is unavailable or failed).
    """
    try:
        terms = parse_symptoms(
            request.form.get("symptoms_text", ""), request.form.getlist("symptoms")
        )
    except InvalidInputError as exc:
        return _render_form(400, exc.message)

    bundle = _model_bundle()
    if bundle is None:
        logger.error("Prediction requested but no model is loaded")
        return _render_form(503, ERR_PREDICTION_UNAVAILABLE)

    matched = match_symptoms(terms, bundle.symptoms)
    try:
        predictions = predict_conditions(bundle, matched.recognized)
    except NoRecognizedSymptomsError:
        # Count only: what the user typed is health data and is never logged.
        logger.info(
            "Nothing recognised, unrecognised_count=%d", len(matched.unrecognized)
        )
        return _render_form(422, ERR_PREDICTION_UNAVAILABLE, matched.unrecognized)
    except PredictionError:
        return _render_form(503, ERR_PREDICTION_UNAVAILABLE)

    # Kept in the signed session so a later "save" can use the server's own
    # result and never values from a form field (Rules.md section 5, item 5).
    session["last_result"] = {
        "symptoms": matched.recognized,
        "unrecognized": matched.unrecognized,
        "predictions": [asdict(p) for p in predictions],
    }
    # 303 + redirect, so refreshing the results page cannot resubmit the form.
    return redirect(url_for("main.results"), code=303)


@bp.get("/results")
def results() -> str | Response:
    """Show the pending result from the session, or go home if there is none."""
    result = session.get("last_result")
    if result is None:
        return redirect(url_for("main.index"), code=303)
    return render_template("results.html", result=result)


@bp.post("/results/save")
def save() -> tuple[str, int] | Response:
    """Save the pending result from the session, then show the saved list.

    Only the session is read: form fields are ignored, so a tampered form cannot
    change what is stored (Rules.md section 5, item 5).
    """
    result = session.get("last_result")
    if result is None:
        # flash() carries the message across the redirect to the home page.
        flash(ERR_NOTHING_TO_SAVE)
        return redirect(url_for("main.index"), code=303)

    try:
        row_id = save_result(
            current_app.config["DATABASE_PATH"],
            result["symptoms"],
            result["predictions"],
        )
    except StorageError:
        # db.py has logged the cause. The result stays in the session and on
        # screen, so the user can simply press Save again.
        return render_template(
            "results.html", result=result, error=ERR_SAVE_FAILED
        ), 500

    # Remove it now: a second Save (double click, back button) finds nothing
    # pending instead of storing the same result twice.
    session.pop("last_result")
    logger.info("Saved result id=%d, symptom_count=%d", row_id, len(result["symptoms"]))
    return redirect(url_for("main.saved"), code=303)


@bp.get("/saved")
def saved() -> str:
    """List the saved results, newest first."""
    entries = list_results(current_app.config["DATABASE_PATH"])
    return render_template("saved.html", entries=entries)
