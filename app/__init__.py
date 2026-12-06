"""HealthTrack AI web application: the application factory."""

import logging
from typing import Any

from flask import Flask, Response, render_template, request
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from app.config import (
    DATABASE_PATH,
    MAX_REQUEST_BYTES,
    MODEL_PATH,
    SECURITY_HEADERS,
    get_secret_key,
)
from app.db import StorageError, init_db
from app.messages import (
    DISCLAIMER,
    ERR_CSRF,
    ERR_INPUT_TOO_LONG,
    ERR_PAGE_NOT_FOUND,
    ERR_SERVER,
)
from app.routes import bp
from app.services.predictor import (
    ModelBundle,
    ModelUnavailableError,
    load_model_bundle,
)
from app.services.symptoms import display_name

logger = logging.getLogger(__name__)


def _load_model(path: str) -> ModelBundle | None:
    """Load the model, or return None so the app can still start without it."""
    try:
        return load_model_bundle(path)
    except ModelUnavailableError:
        # The service has already logged the failure with its stack trace.
        return None


def _error_page(message: str, status: int) -> tuple[str, int]:
    """Render the friendly error page; the message never contains internals."""
    return render_template("error.html", message=message), status


def _add_error_handlers(app: Flask) -> None:
    """Map CSRF, oversized requests, unreadable storage, 404 and 500 to error.html."""

    @app.errorhandler(CSRFError)
    def csrf_failed(error: CSRFError) -> tuple[str, int]:
        logger.warning("Rejected a POST: %s", error.description)
        return _error_page(ERR_CSRF, 400)

    @app.errorhandler(StorageError)
    def storage_failed(error: StorageError) -> tuple[str, int]:
        # Reading the saved list failed. db.py has already logged the cause.
        return _error_page(ERR_SERVER, 500)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(error: RequestEntityTooLarge) -> tuple[str, int]:
        # The size is safe to log; the body is never read, so none of it is.
        logger.warning(
            "Rejected an oversized request: content_length=%s limit=%d",
            request.content_length,
            MAX_REQUEST_BYTES,
        )
        return _error_page(ERR_INPUT_TOO_LONG, 413)

    @app.errorhandler(404)
    def not_found(error: HTTPException) -> tuple[str, int]:
        return _error_page(ERR_PAGE_NOT_FOUND, 404)

    @app.errorhandler(500)
    def server_error(error: HTTPException) -> tuple[str, int]:
        # Flask has already logged the original exception with its traceback.
        return _error_page(ERR_SERVER, 500)


def _refuse_undeclared_body_sizes(app: Flask) -> None:
    """Refuse request bodies that do not declare their size (chunked uploads).

    MAX_CONTENT_LENGTH is checked against the Content-Length header. A chunked body
    has none, and Werkzeug would then quietly cut it off at the limit and carry on
    with the cut-off text (measured on the development server). Browsers never send
    a form that way, so such a request is refused outright. This hook must be
    registered before CSRFProtect so that it runs before the form is read.
    """

    @app.before_request
    def refuse_chunked_bodies() -> None:
        if request.content_length is None and request.headers.get("Transfer-Encoding"):
            raise RequestEntityTooLarge()


def _add_security_headers(app: Flask) -> None:
    """Attach the security headers to every response."""

    @app.after_request
    def set_headers(response: Response) -> Response:
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        return response


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Build the Flask app: config, CSRF, model, routes, headers, error pages.

    Args:
        test_config: Optional settings that override the defaults (used by tests).
    """
    app = Flask(__name__)
    app.logger.setLevel(logging.INFO)
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MODEL_PATH=str(MODEL_PATH),
        DATABASE_PATH=str(DATABASE_PATH),
        MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
    )
    app.config.update(test_config or {})
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = get_secret_key()

    _refuse_undeclared_body_sizes(app)
    CSRFProtect(app)
    # Fail fast: if the database cannot be created, StorageError stops startup
    # with the logged cause, rather than starting an app whose saves cannot work.
    init_db(app.config["DATABASE_PATH"])
    # None when the model could not be loaded; routes then answer with 503.
    app.extensions["model_bundle"] = _load_model(app.config["MODEL_PATH"])
    # Symptom labels come from display_name(), never hand-typed in templates.
    app.jinja_env.filters["display_name"] = display_name
    app.context_processor(lambda: {"DISCLAIMER": DISCLAIMER})
    app.register_blueprint(bp)
    _add_security_headers(app)
    _add_error_handlers(app)
    return app
