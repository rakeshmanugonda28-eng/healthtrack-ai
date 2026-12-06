"""Tests for the Flask app: pages, validation, results, errors, CSRF and headers."""

import logging
import re
import runpy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from app.config import SECURITY_HEADERS
from app.messages import (
    DISCLAIMER,
    ERR_CSRF,
    ERR_INPUT_TOO_LONG,
    ERR_NO_SYMPTOMS,
    ERR_PAGE_NOT_FOUND,
    ERR_PREDICTION_UNAVAILABLE,
    ERR_SERVER,
)
from app.routes import format_percent
from app.services.predictor import PredictionError
from ml.profiles import SYMPTOMS

APP_DIR = Path(__file__).resolve().parents[1] / "app"
RUN_PY = Path(__file__).resolve().parents[1] / "run.py"

ALERT = re.compile(r'<div class="alert"[^>]*role="alert"[^>]*>(.*?)</div>', re.S)
INFO = re.compile(r'<div class="alert alert-neutral" role="status">(.*?)</div>', re.S)
PERCENTS = re.compile(r'<span class="condition-percent">(.*?)</span>')
CSRF_FIELD = re.compile(r'name="csrf_token" value="([^"]+)"')


def _text(response: TestResponse) -> str:
    return response.get_data(as_text=True)


def _alert(response: TestResponse) -> str:
    """The text inside the error alert, or '' if the page has none."""
    match = ALERT.search(_text(response))
    return " ".join(match.group(1).split()) if match else ""


def _predict(
    client: FlaskClient, text: str = "", ticked: list[str] | None = None
) -> TestResponse:
    return client.post(
        "/predict", data={"symptoms_text": text, "symptoms": ticked or []}
    )


# --- home page ----------------------------------------------------------------


def test_home_page_shows_the_form_with_a_checkbox_per_symptom(
    client: FlaskClient,
) -> None:
    response = client.get("/")
    page = _text(response)
    assert response.status_code == 200
    assert 'name="symptoms_text"' in page
    assert page.count('type="checkbox"') == len(SYMPTOMS)
    assert "Sore throat" in page and "sore_throat" in page  # label vs. value
    assert CSRF_FIELD.search(page)


def test_home_page_input_has_a_visible_label_and_a_hint(client: FlaskClient) -> None:
    page = _text(client.get("/"))
    assert '<label for="symptoms_text">' in page
    assert 'aria-describedby="symptoms_hint' in page
    assert 'id="symptoms_hint"' in page


def test_home_page_marks_the_current_nav_link(client: FlaskClient) -> None:
    assert 'aria-current="page"' in _text(client.get("/"))


@pytest.mark.parametrize("path", ["/", "/nope"])
def test_pages_show_the_disclaimer(client: FlaskClient, path: str) -> None:
    assert DISCLAIMER in _text(client.get(path))


def test_results_page_shows_the_disclaimer(client: FlaskClient) -> None:
    _predict(client, "fever")
    assert DISCLAIMER in _text(client.get("/results"))


def test_pages_declare_language_and_viewport(client: FlaskClient) -> None:
    page = _text(client.get("/"))
    assert '<html lang="en">' in page
    assert (
        '<meta name="viewport" content="width=device-width, initial-scale=1">' in page
    )


# --- empty and over-long input (400) ------------------------------------------


@pytest.mark.parametrize("text", ["", "   ", ",", " , ,, "])
def test_empty_submit_shows_the_required_message_with_400(
    client: FlaskClient, text: str
) -> None:
    response = _predict(client, text)
    assert response.status_code == 400
    assert ERR_NO_SYMPTOMS in _alert(response)


def test_over_long_submit_shows_the_too_long_message_with_400(
    client: FlaskClient,
) -> None:
    response = _predict(client, ", ".join(f"s{i}" for i in range(21)))
    assert response.status_code == 400
    assert ERR_INPUT_TOO_LONG in _alert(response)


def test_text_over_the_character_limit_is_rejected_with_400(
    client: FlaskClient,
) -> None:
    response = _predict(client, "fever," * 100)
    assert response.status_code == 400
    assert ERR_INPUT_TOO_LONG in _alert(response)


def test_error_alert_is_announced_and_linked_to_the_field(client: FlaskClient) -> None:
    page = _text(_predict(client, ""))
    assert 'role="alert"' in page
    assert "<strong>Error:</strong>" in page  # not colour-only
    assert 'aria-invalid="true"' in page
    assert "form-error" in page


def test_rejected_form_keeps_what_the_user_typed_and_ticked(
    client: FlaskClient,
) -> None:
    too_many = ", ".join(f"s{i}" for i in range(21))
    page = _text(_predict(client, too_many, ["fever"]))
    assert f'value="{too_many}"' in page
    assert re.search(r'value="fever"\s+checked', page)
    assert 'class="chip is-selected"' in page


def test_rejected_submit_leaves_no_pending_result(client: FlaskClient) -> None:
    _predict(client, "")
    response = client.get("/results")
    assert response.status_code == 303


# --- nothing recognised (422) -------------------------------------------------


def test_unrecognised_symptoms_show_unable_to_predict_with_422(
    client: FlaskClient,
) -> None:
    response = _predict(client, "xyzzy")
    assert response.status_code == 422
    assert ERR_PREDICTION_UNAVAILABLE in _alert(response)


def test_unrecognised_terms_are_listed_for_the_user(client: FlaskClient) -> None:
    alert = _alert(_predict(client, "xyzzy, Sore Thorat"))
    assert "We did not recognise: xyzzy, sore thorat" in alert


def test_unrecognised_text_is_escaped_in_the_page(client: FlaskClient) -> None:
    page = _text(_predict(client, "<script>alert(1)</script>"))
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_unrecognised_submit_leaves_no_pending_result(client: FlaskClient) -> None:
    _predict(client, "xyzzy")
    assert client.get("/results").status_code == 303


def test_unrecognised_submit_logs_a_count_and_never_the_text(
    client: FlaskClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        _predict(client, "secretword")
    assert "unrecognised_count=1" in caplog.text
    assert "secretword" not in caplog.text


# --- successful prediction ----------------------------------------------------


def test_valid_submit_redirects_to_results_with_303(client: FlaskClient) -> None:
    response = _predict(client, "fever, cough, headache")
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/results")


def test_results_show_at_least_three_conditions_with_percentages(
    client: FlaskClient,
) -> None:
    response = client.post(
        "/predict",
        data={"symptoms_text": "fever, cough, headache"},
        follow_redirects=True,
    )
    page = _text(response)
    percents = PERCENTS.findall(page)
    assert response.status_code == 200
    assert len(percents) >= 3
    assert all(re.fullmatch(r"\d+\.\d%|&lt;0\.1%|&gt;99\.9%", p) for p in percents)
    assert page.count("<progress") == len(percents)


def test_results_list_the_symptoms_used_with_display_names(
    client: FlaskClient,
) -> None:
    _predict(client, "fever, sore-throat")
    page = _text(client.get("/results"))
    assert '<li class="chip chip-static">Fever</li>' in page
    assert '<li class="chip chip-static">Sore throat</li>' in page


def test_results_are_sorted_from_most_to_least_likely(client: FlaskClient) -> None:
    _predict(client, "fever, cough")
    with client.session_transaction() as session:
        confidences = [p["confidence"] for p in session["last_result"]["predictions"]]
    assert confidences == sorted(confidences, reverse=True)
    assert len(confidences) == 5


def test_results_show_unrecognised_terms_in_a_separate_notice(
    client: FlaskClient,
) -> None:
    _predict(client, "fever, wobbly")
    match = INFO.search(_text(client.get("/results")))
    assert match and "wobbly" in match.group(1)


def test_results_have_no_notice_when_everything_was_recognised(
    client: FlaskClient,
) -> None:
    _predict(client, "fever")
    assert INFO.search(_text(client.get("/results"))) is None


def test_everyday_wording_is_matched_through_aliases(client: FlaskClient) -> None:
    _predict(client, "Tired")
    assert "Fatigue" in _text(client.get("/results"))


def test_ticked_boxes_alone_are_enough_to_predict(client: FlaskClient) -> None:
    assert _predict(client, "", ["fever", "cough"]).status_code == 303


def test_typed_and_ticked_symptoms_are_merged(client: FlaskClient) -> None:
    _predict(client, "fever", ["cough"])
    page = _text(client.get("/results"))
    assert "Fever" in page and "Cough" in page


def test_results_show_tiny_confidences_as_less_than_a_tenth_of_a_percent(
    client: FlaskClient,
) -> None:
    with client.session_transaction() as session:
        session["last_result"] = {
            "symptoms": ["fever"],
            "unrecognized": [],
            "predictions": [
                {"condition": "A", "confidence": 0.5},
                {"condition": "B", "confidence": 0.0005},
                {"condition": "C", "confidence": 0.0},
            ],
        }
    assert PERCENTS.findall(_text(client.get("/results"))) == [
        "50.0%",
        "&lt;0.1%",
        "&lt;0.1%",
    ]


@pytest.mark.parametrize(
    ("confidence", "expected"),
    [
        (0.0, "<0.1%"),
        (0.0001, "<0.1%"),
        (0.000999, "<0.1%"),
        (0.001, "0.1%"),
        (0.0047, "0.5%"),
        (0.6249, "62.5%"),
        (0.999, "99.9%"),
        (0.99901, ">99.9%"),
        (0.9996, ">99.9%"),
        (1.0, ">99.9%"),
    ],
)
def test_format_percent_uses_one_decimal_and_marks_extreme_values(
    confidence: float, expected: str
) -> None:
    assert format_percent(confidence) == expected


def test_results_show_near_certain_confidences_as_more_than_99_9_percent(
    client: FlaskClient,
) -> None:
    with client.session_transaction() as session:
        session["last_result"] = {
            "symptoms": ["fever"],
            "unrecognized": [],
            "predictions": [
                {"condition": "A", "confidence": 0.99996},
                {"condition": "B", "confidence": 0.999},
                {"condition": "C", "confidence": 0.00004},
            ],
        }
    page = _text(client.get("/results"))
    assert PERCENTS.findall(page) == ["&gt;99.9%", "99.9%", "&lt;0.1%"]
    assert 'aria-label="A, &gt;99.9%"' in page
    assert "100.0%" not in page


def test_refreshing_the_results_page_does_not_resubmit_the_form(
    client: FlaskClient,
) -> None:
    assert _predict(client, "fever").status_code == 303
    assert client.get("/results").status_code == 200
    assert client.get("/results").status_code == 200  # a refresh is another GET
    assert client.get("/predict").status_code == 405  # the form can't be re-sent by GET


def test_results_without_a_pending_result_redirect_home(client: FlaskClient) -> None:
    response = client.get("/results")
    assert response.status_code == 303
    assert response.headers["Location"] == "/"


def test_results_page_links_back_to_the_form(client: FlaskClient) -> None:
    _predict(client, "fever")
    assert 'href="/"' in _text(client.get("/results"))
    assert "Check again" in _text(client.get("/results"))


def test_the_model_is_loaded_once_at_startup_not_per_request(
    make_app: Callable[..., Flask], monkeypatch: pytest.MonkeyPatch
) -> None:
    import app as app_module

    calls = []
    real_load = app_module.load_model_bundle
    monkeypatch.setattr(
        app_module,
        "load_model_bundle",
        lambda path: calls.append(path) or real_load(path),
    )
    client = make_app().test_client()
    for _ in range(3):
        _predict(client, "fever")
    assert len(calls) == 1


# --- model unavailable (503) --------------------------------------------------


def test_app_starts_without_a_model_and_the_form_still_loads(
    make_app: Callable[..., Flask], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        client = make_app(MODEL_PATH=str(tmp_path / "missing.joblib")).test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert 'type="checkbox"' not in _text(
        response
    )  # the vocabulary comes from the model
    assert any(r.levelno == logging.ERROR for r in caplog.records)


def test_prediction_without_a_model_shows_unable_to_predict_with_503(
    make_app: Callable[..., Flask], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    client = make_app(MODEL_PATH=str(tmp_path / "missing.joblib")).test_client()
    with caplog.at_level(logging.ERROR):
        response = _predict(client, "fever, cough")
    assert response.status_code == 503
    assert ERR_PREDICTION_UNAVAILABLE in _alert(response)
    assert "no model is loaded" in caplog.text


def test_empty_submit_without_a_model_still_reports_the_empty_input(
    make_app: Callable[..., Flask], tmp_path: Path
) -> None:
    client = make_app(MODEL_PATH=str(tmp_path / "missing.joblib")).test_client()
    response = _predict(client, "")
    assert response.status_code == 400
    assert ERR_NO_SYMPTOMS in _alert(response)


def test_a_model_failure_shows_unable_to_predict_with_503(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise PredictionError("boom")

    monkeypatch.setattr("app.routes.predict_conditions", fail)
    response = _predict(client, "fever")
    assert response.status_code == 503
    assert ERR_PREDICTION_UNAVAILABLE in _alert(response)
    assert "boom" not in _text(response)


# --- CSRF ---------------------------------------------------------------------


def test_post_without_a_csrf_token_is_rejected(
    make_app: Callable[..., Flask],
) -> None:
    client = make_app(WTF_CSRF_ENABLED=True).test_client()
    response = _predict(client, "fever, cough")
    assert response.status_code == 400
    assert ERR_CSRF in _text(response)
    with client.session_transaction() as session:
        assert "last_result" not in session


def test_post_with_a_wrong_csrf_token_is_rejected(
    make_app: Callable[..., Flask],
) -> None:
    client = make_app(WTF_CSRF_ENABLED=True).test_client()
    client.get("/")
    response = client.post(
        "/predict", data={"symptoms_text": "fever", "csrf_token": "forged"}
    )
    assert response.status_code == 400


def test_post_with_the_token_from_the_form_is_accepted(
    make_app: Callable[..., Flask],
) -> None:
    client = make_app(WTF_CSRF_ENABLED=True).test_client()
    token = CSRF_FIELD.search(_text(client.get("/"))).group(1)
    response = client.post(
        "/predict", data={"symptoms_text": "fever", "csrf_token": token}
    )
    assert response.status_code == 303


def test_csrf_protection_is_on_by_default() -> None:
    from app import create_app

    client = create_app({"SECRET_KEY": "x", "TESTING": True}).test_client()
    assert _predict(client, "fever").status_code == 400


# --- security headers, cookies and CSP-safe pages -----------------------------


@pytest.mark.parametrize("path", ["/", "/nope", "/results", "/static/css/style.css"])
def test_every_response_carries_the_security_headers(
    client: FlaskClient, path: str
) -> None:
    headers = client.get(path).headers
    assert SECURITY_HEADERS == {
        "Content-Security-Policy": "default-src 'self'",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "same-origin",
    }
    for name, value in SECURITY_HEADERS.items():
        assert headers[name] == value


def test_session_cookie_is_http_only_and_same_site_lax(client: FlaskClient) -> None:
    cookies = _predict(client, "fever").headers.getlist("Set-Cookie")
    assert cookies
    assert all("HttpOnly" in c and "SameSite=Lax" in c for c in cookies)


def test_pages_use_no_inline_scripts_styles_or_event_handlers(
    client: FlaskClient,
) -> None:
    pages = [client.get("/"), _predict(client, "xyzzy"), client.get("/nope")]
    _predict(client, "fever, wobbly")
    pages.append(client.get("/results"))
    for response in pages:
        page = _text(response)
        assert "<style" not in page
        assert not re.search(r"\sstyle=", page)
        assert not re.search(r"\son[a-z]+=", page)
        assert all('src="' in tag for tag in re.findall(r"<script[^>]*>", page))


def test_static_files_are_served(client: FlaskClient) -> None:
    css = client.get("/static/css/style.css")
    js = client.get("/static/js/symptoms.js")
    assert css.status_code == 200 and css.mimetype == "text/css"
    assert js.status_code == 200
    assert "--color-primary" in _text(css)


# --- SECRET_KEY ---------------------------------------------------------------


def test_secret_key_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from app import create_app

    monkeypatch.setenv("SECRET_KEY", "key-from-the-environment")
    with caplog.at_level(logging.WARNING):
        app = create_app({"TESTING": True})
    assert app.config["SECRET_KEY"] == "key-from-the-environment"
    assert "SECRET_KEY is not set" not in caplog.text


@pytest.mark.parametrize("value", [None, ""])
def test_missing_secret_key_gives_a_random_key_and_a_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, value: str | None
) -> None:
    from app import create_app

    if value is None:
        monkeypatch.delenv("SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("SECRET_KEY", value)
    with caplog.at_level(logging.WARNING):
        first = create_app({"TESTING": True}).config["SECRET_KEY"]
        second = create_app({"TESTING": True}).config["SECRET_KEY"]
    assert len(first) >= 32 and first != second
    assert "SECRET_KEY is not set" in caplog.text
    assert first not in caplog.text


def test_no_secret_is_hard_coded_in_the_application_code() -> None:
    for path in APP_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"SECRET_KEY\W{1,4}[=:]\s*[\"']", text), path.name


# --- error pages --------------------------------------------------------------


def test_unknown_url_shows_a_friendly_404_page(client: FlaskClient) -> None:
    response = client.get("/no-such-page")
    page = _text(response)
    assert response.status_code == 404
    assert ERR_PAGE_NOT_FOUND in page
    assert 'href="/"' in page and "Traceback" not in page


def test_an_unhandled_error_shows_a_friendly_500_without_internals(
    make_app: Callable[..., Flask], caplog: pytest.LogCaptureFixture
) -> None:
    app = make_app(PROPAGATE_EXCEPTIONS=False)

    @app.get("/boom")
    def boom() -> str:
        raise RuntimeError("secret detail in C:/internal/path.py")

    with caplog.at_level(logging.ERROR):
        response = app.test_client().get("/boom")
    page = _text(response)
    assert response.status_code == 500
    assert ERR_SERVER in page
    assert "secret detail" not in page and "Traceback" not in page
    assert any(r.levelno == logging.ERROR for r in caplog.records)


# --- run.py -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("flask_debug", "expected"),
    [(None, False), ("0", False), ("true", False), ("1", True)],
)
def test_debug_mode_is_on_only_when_flask_debug_is_1(
    monkeypatch: pytest.MonkeyPatch, flask_debug: str | None, expected: bool
) -> None:
    seen: dict[str, Any] = {}
    monkeypatch.setattr(Flask, "run", lambda self, **kwargs: seen.update(kwargs))
    if flask_debug is None:
        monkeypatch.delenv("FLASK_DEBUG", raising=False)
    else:
        monkeypatch.setenv("FLASK_DEBUG", flask_debug)
    runpy.run_path(str(RUN_PY), run_name="__main__")
    assert seen["debug"] is expected
