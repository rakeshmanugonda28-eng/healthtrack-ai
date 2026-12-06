"""Routes: turn HTTP requests into service calls and render templates.

No business logic lives here; parsing and prediction are in app/services/.
"""

from flask import Blueprint, render_template

bp = Blueprint("main", __name__)


@bp.get("/")
def index() -> str:
    """Show the symptom form."""
    return render_template("index.html")
