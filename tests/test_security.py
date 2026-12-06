"""One test group per item of Rules.md section 5 (the Phase 5 security pass).

Several items are also covered where the behaviour lives (test_db.py, test_routes.py);
the tests here close the gaps and guard the rules that are about the whole codebase.
"""

import logging
import os
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from app.config import SECURITY_HEADERS
from app.messages import ERR_CSRF

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
CSRF_FIELD = re.compile(r'name="csrf_token" value="([^"]+)"')

# The documented routes (Architecture.md section 7). A new route must be added here
# on purpose, which makes it visible in review.
EXPECTED_ROUTES = {
    ("/", ("GET",)),
    ("/predict", ("POST",)),
    ("/results", ("GET",)),
    ("/results/save", ("POST",)),
    ("/saved", ("GET",)),
    ("/static/<path:filename>", ("GET",)),
}


def _python_files() -> Iterator[Path]:
    yield from APP_DIR.rglob("*.py")
    yield from (ROOT / "ml").rglob("*.py")
    yield ROOT / "run.py"


def _text(response: TestResponse) -> str:
    return response.get_data(as_text=True)


# --- the routes that exist ------------------------------------------------------


def test_only_the_documented_routes_exist(app: Flask) -> None:
    found = {
        (rule.rule, tuple(sorted(rule.methods - {"HEAD", "OPTIONS"})))
        for rule in app.url_map.iter_rules()
    }
    assert found == EXPECTED_ROUTES


# --- 1. CSRF protection on every POST --------------------------------------------


def test_every_post_route_rejects_a_request_without_a_csrf_token(
    make_app: Callable[..., Flask],
) -> None:
    app = make_app(WTF_CSRF_ENABLED=True)
    post_paths = [
        rule.rule
        for rule in app.url_map.iter_rules()
        if "POST" in rule.methods and rule.endpoint != "static"
    ]
    assert sorted(post_paths) == ["/predict", "/results/save"]
    for path in post_paths:
        response = app.test_client().post(path, data={"symptoms_text": "fever"})
        assert response.status_code == 400, path
        assert ERR_CSRF in _text(response), path


def test_every_post_form_in_the_templates_contains_a_csrf_token() -> None:
    forms = []
    for path in (APP_DIR / "templates").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        forms += re.findall(r'<form[^>]*method="post"[^>]*>.*?</form>', text, re.S)
    assert len(forms) >= 2  # the symptom form and the save form
    assert all("csrf_token()" in form for form in forms)


# --- 2. auto-escaping stays on; no |safe or Markup on user-derived data ----------


def test_jinja_auto_escaping_is_on_for_html_templates(app: Flask) -> None:
    assert app.jinja_env.autoescape("index.html")  # a function in Flask: truthy


def test_templates_never_switch_off_escaping() -> None:
    for path in (APP_DIR / "templates").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\|\s*safe\b", text), path.name
        assert not re.search(r"autoescape\s+false", text), path.name


def test_python_code_never_marks_text_as_safe_html() -> None:
    for path in APP_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "Markup(" not in text and "markupsafe" not in text, path.name


# --- 3. parameterised SQL only ---------------------------------------------------


def test_only_db_py_talks_to_sqlite() -> None:
    for path in _python_files():
        if path.name != "db.py" or path.parent.name != "app":
            assert "sqlite3" not in path.read_text(encoding="utf-8"), path


# (The syntax-tree check that db.py never builds SQL from strings is in test_db.py.)


# --- 6. SECRET_KEY from the environment, nothing secret in the repository -------


def test_env_files_are_ignored_by_git_and_the_example_holds_only_placeholders() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in ignored and "instance/" in ignored
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "SECRET_KEY=replace-with-a-long-random-string" in example
    assert not re.search(r"\b[0-9a-f]{32,}\b", example)  # no real-looking key


def test_no_long_hex_or_base64_secret_literals_in_the_code() -> None:
    long_literal = re.compile(r"[\"'][A-Za-z0-9+/=_-]{40,}[\"']")
    for path in _python_files():
        for line in path.read_text(encoding="utf-8").splitlines():
            if long_literal.search(line) and "http" not in line:
                pytest.fail(f"{path.name}: possible secret literal: {line.strip()}")


# --- 7. session cookie flags, on every response that sets one -------------------


def _flows(client: FlaskClient) -> list[TestResponse]:
    """Responses from a full visit: form, rejected input, prediction, save, list."""
    responses = [client.get("/")]
    responses.append(client.post("/predict", data={"symptoms_text": ""}))
    responses.append(client.post("/predict", data={"symptoms_text": "fever, cough"}))
    responses.append(client.get("/results"))
    responses.append(client.post("/results/save"))
    responses.append(client.post("/results/save"))  # nothing pending: flash message
    responses.append(client.get("/"))
    responses.append(client.get("/saved"))
    return responses


def test_every_session_cookie_is_http_only_and_same_site_lax(
    client: FlaskClient,
) -> None:
    cookies = [c for r in _flows(client) for c in r.headers.getlist("Set-Cookie")]
    assert len(cookies) >= 3
    for cookie in cookies:
        assert cookie.startswith("session=")
        assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


# --- 8. security headers on every response ---------------------------------------


def test_every_kind_of_response_carries_the_security_headers(
    make_app: Callable[..., Flask],
) -> None:
    client = make_app().test_client()
    responses = _flows(client)  # 200, 303, 400
    responses.append(client.post("/predict", data={"symptoms_text": "xyzzy"}))  # 422
    responses.append(client.get("/predict"))  # 405
    responses.append(client.get("/no-such-page"))  # 404
    responses.append(client.get("/static/css/style.css"))  # static file
    responses.append(client.get("/static/missing.css"))  # static 404
    big = "x=" + "y" * 100_000
    responses.append(  # 413
        client.post(
            "/predict", data=big, content_type="application/x-www-form-urlencoded"
        )
    )
    strict = make_app(WTF_CSRF_ENABLED=True).test_client()
    responses.append(
        strict.post("/predict", data={"symptoms_text": "fever"})
    )  # CSRF 400
    assert {r.status_code for r in responses} >= {200, 303, 400, 404, 405, 413, 422}
    for response in responses:
        for name, value in SECURITY_HEADERS.items():
            assert response.headers.get(name) == value, (response.status_code, name)


# --- 9. debug mode is off unless FLASK_DEBUG=1 -----------------------------------


def test_debug_mode_is_off_by_default(
    monkeypatch: pytest.MonkeyPatch, make_app: Callable[..., Flask]
) -> None:
    monkeypatch.delenv("FLASK_DEBUG", raising=False)
    assert make_app().debug is False


def test_the_code_never_turns_debug_on_by_itself() -> None:
    for path in _python_files():
        text = path.read_text(encoding="utf-8")
        assert "DEBUG=True" not in text and "debug=True" not in text, path.name
        assert "use_reloader" not in text and "use_debugger" not in text, path.name


# --- 10. only model files we generated -------------------------------------------


def test_the_app_never_accepts_an_uploaded_file() -> None:
    for path in APP_DIR.rglob("*.py"):
        assert "request.files" not in path.read_text(encoding="utf-8"), path.name
    for path in (APP_DIR / "templates").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert 'type="file"' not in text and "multipart" not in text, path.name


def test_only_the_predictor_loads_pickled_files_and_only_from_the_config_path() -> None:
    for path in APP_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        loads = "joblib.load" in text or "pickle.load" in text
        assert loads == (path.name == "predictor.py"), path.name
    routes = (APP_DIR / "routes.py").read_text(encoding="utf-8")
    assert "load_model_bundle" not in routes  # never loaded per request


# --- 11. no PII, no network calls at runtime -------------------------------------

NETWORK_MODULES = (
    "requests",
    "urllib.request",
    "http.client",
    "httpx",
    "aiohttp",
    "socket",
    "smtplib",
    "ftplib",
    "telnetlib",
)


def test_the_code_imports_no_networking_module() -> None:
    for path in _python_files():
        text = path.read_text(encoding="utf-8")
        for module in NETWORK_MODULES:
            pattern = rf"^\s*(import|from)\s+{re.escape(module)}\b"
            assert not re.search(pattern, text, re.M), f"{path.name} imports {module}"


def test_pages_and_assets_load_nothing_from_another_site() -> None:
    files = [
        *(APP_DIR / "templates").glob("*.html"),
        *(APP_DIR / "static").rglob("*.*"),
    ]
    assert files
    for path in files:
        assert not re.search(r"https?://|//cdn\.", path.read_text(encoding="utf-8")), (
            path.name
        )


def test_the_forms_collect_only_symptoms() -> None:
    fields: set[str] = set()
    for path in (APP_DIR / "templates").glob("*.html"):
        fields |= set(re.findall(r'<input[^>]*name="([^"]+)"', path.read_text("utf-8")))
    assert fields == {"csrf_token", "symptoms_text", "symptoms"}


# --- NFR-4: symptom content is never written to logs -----------------------------


def test_no_symptom_or_result_text_reaches_the_logs_during_a_full_visit(
    make_app: Callable[..., Flask], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        client = make_app().test_client()
        client.post("/predict", data={"symptoms_text": "fever, cough, wobblything"})
        client.get("/results")
        client.post("/results/save")
        client.get("/saved")
        client.post("/predict", data={"symptoms_text": "burning_urination"})
        client.post("/predict", data={"symptoms_text": "xyzzyplugh"})
        client.post("/predict", data={"symptoms_text": "x" * 600})
        client.post(
            "/predict", data={"symptoms_text": "headache"} | {"pad": "y" * 99_999}
        )
    assert caplog.records  # the visit did log something
    log = caplog.text.lower()
    for private in (
        "fever",
        "cough",
        "wobblything",
        "burning",
        "xyzzyplugh",
        "headache",
    ):
        assert private not in log, private
    for condition in ("influenza", "pneumonia", "migraine", "common cold"):
        assert condition not in log, condition


# --- 12. dependency versions are pinned ------------------------------------------


@pytest.mark.parametrize("name", ["requirements.txt", "requirements-dev.txt"])
def test_every_requirement_is_pinned_to_an_exact_version(name: str) -> None:
    lines = [
        line.strip()
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert lines
    for line in lines:
        assert line == "-r requirements.txt" or re.fullmatch(
            r"[A-Za-z0-9_.-]+==\d+(\.\d+)+", line
        ), line


def test_no_environment_variable_is_needed_to_start_the_tests(
    monkeypatch: pytest.MonkeyPatch, make_app: Callable[..., Flask]
) -> None:
    for name in ("SECRET_KEY", "MODEL_PATH", "DATABASE_PATH", "FLASK_DEBUG"):
        monkeypatch.delenv(name, raising=False)
    assert "SECRET_KEY" not in os.environ
    app: Any = make_app()
    assert app.test_client().get("/").status_code == 200
