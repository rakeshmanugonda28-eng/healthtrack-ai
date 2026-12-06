"""Shared pytest fixtures."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.services.predictor import ModelBundle, load_model_bundle
from ml.train import MODEL_PATH

# CSRF is off by default so most tests can post forms directly; the CSRF tests
# switch it back on. The key is a test value, never a real secret.
TEST_CONFIG: dict[str, Any] = {
    "TESTING": True,
    "SECRET_KEY": "test-secret-key",
    "WTF_CSRF_ENABLED": False,
}


@pytest.fixture(scope="session")
def model_bundle() -> ModelBundle:
    """The real committed model, loaded once for the whole test session."""
    return load_model_bundle(MODEL_PATH)


@pytest.fixture
def db_path(tmp_path: Path) -> str:
    """A fresh database file in a temporary folder (deleted by pytest later)."""
    return str(tmp_path / "test.db")


@pytest.fixture(autouse=True)
def _never_touch_the_real_database(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Point the default database path at a temporary file for every test.

    Tests that call create_app() without a DATABASE_PATH (for example the
    run.py test) would otherwise create instance/healthtrack.db (Rules.md
    section 6: tests never touch it).
    """
    monkeypatch.setattr("app.DATABASE_PATH", tmp_path / "default.db")


@pytest.fixture
def make_app(db_path: str) -> Callable[..., Flask]:
    """Return a factory, so a test can build an app inside its own body.

    Building inside the test means the app's startup logs are captured by caplog.
    """

    def build(**overrides: Any) -> Flask:
        return create_app({**TEST_CONFIG, "DATABASE_PATH": db_path, **overrides})

    return build


@pytest.fixture
def app(make_app: Callable[..., Flask]) -> Flask:
    """An app using the real committed model."""
    return make_app()


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    """A test client for the default app (cookies persist between requests)."""
    return app.test_client()
