"""Tests for the Flask app: pages, validation, results, errors, CSRF and headers."""

import io
import logging
import re
import runpy
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest
from flask import Flask
from flask.testing import FlaskClient
from markupsafe import escape
from werkzeug.test import TestResponse

from app.config import MAX_REQUEST_BYTES, SECURITY_HEADERS
from app.db import list_results
from app.messages import (
    DISCLAIMER,
    ERR_CSRF,
    ERR_INPUT_TOO_LONG,
    ERR_NO_SYMPTOMS,
    ERR_NOTHING_TO_SAVE,
    ERR_PAGE_NOT_FOUND,
    ERR_PREDICTION_UNAVAILABLE,
    ERR_SAVE_FAILED,
    ERR_SERVER,
)
from app.routes import format_percent, format_timestamp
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


@pytest.mark.parametrize(
    "path", ["/", "/nope", "/results", "/saved", "/static/css/style.css"]
)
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
    client.post("/results/save")
    pages.append(client.get("/saved"))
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


# --- saving results and the saved page ----------------------------------------

CARD_TITLE = re.compile(r'<h2 id="saved-\d+"><time datetime="[^"]+">(.*?)</time></h2>')
CARD = re.compile(r'<article class="card".*?</article>', re.S)
CHIPS = re.compile(r'<li class="chip chip-static">(.*?)</li>')

INJECTION = "'); DROP TABLE saved_results;--"


def _save(client: FlaskClient) -> TestResponse:
    return client.post("/results/save")


def _flash(response: TestResponse) -> list[str]:
    """Texts of the neutral status messages on a page."""
    return [
        " ".join(re.sub(r"<[^>]+>", "", m).split())
        for m in INFO.findall(_text(response))
    ]


def _stored(app: Flask) -> list[dict[str, Any]]:
    return list_results(app.config["DATABASE_PATH"])


def test_header_links_to_saved_results_on_every_page(client: FlaskClient) -> None:
    for path in ("/", "/saved", "/nope"):
        page = _text(client.get(path))
        assert '<a href="/saved"' in page and ">Saved results</a>" in page


def test_the_saved_page_marks_only_its_own_nav_link_as_current(
    client: FlaskClient,
) -> None:
    page = _text(client.get("/saved"))
    assert page.count('aria-current="page"') == 1
    assert re.search(r'<a href="/saved" aria-current="page">Saved results</a>', page)
    assert 'aria-current="page">Check symptoms' not in page


def test_results_page_has_a_save_button_in_a_csrf_protected_form(
    make_app: Callable[..., Flask],
) -> None:
    client = make_app(WTF_CSRF_ENABLED=True).test_client()
    token = CSRF_FIELD.search(_text(client.get("/"))).group(1)
    client.post("/predict", data={"symptoms_text": "fever", "csrf_token": token})
    page = _text(client.get("/results"))
    form = re.search(
        r'<form method="post" action="/results/save">(.*?)</form>', page, re.S
    )
    assert form, "the Save form is missing"
    assert CSRF_FIELD.search(form.group(1))
    assert ">Save result</button>" in form.group(1)


def test_saving_redirects_to_the_saved_page_with_303(client: FlaskClient) -> None:
    _predict(client, "fever, cough")
    response = _save(client)
    assert response.status_code == 303
    assert response.headers["Location"] == "/saved"


def test_saved_page_is_empty_before_anything_is_saved(client: FlaskClient) -> None:
    response = client.get("/saved")
    assert response.status_code == 200
    assert "No saved results yet." in _text(response)
    assert "<article" not in _text(response)


def test_saved_page_shows_time_symptoms_and_predictions(client: FlaskClient) -> None:
    _predict(client, "fever, cough, headache")
    shown_on_results = PERCENTS.findall(_text(client.get("/results")))
    _save(client)
    page = _text(client.get("/saved"))
    [title] = CARD_TITLE.findall(page)
    assert re.fullmatch(r"\d{1,2} [A-Z][a-z]{2} \d{4}, \d\d:\d\d UTC", title)
    assert CHIPS.findall(page) == ["Fever", "Cough", "Headache"]
    assert PERCENTS.findall(page) == shown_on_results
    assert len(shown_on_results) >= 3
    assert page.count("<progress") == len(shown_on_results)


def test_the_newest_saved_result_is_at_the_top(client: FlaskClient) -> None:
    _predict(client, "fever")
    _save(client)
    _predict(client, "burning_urination")
    _save(client)
    cards = CARD.findall(_text(client.get("/saved")))
    assert len(cards) == 2
    assert "Burning urination" in cards[0] and "Fever" not in cards[0]
    assert "Fever" in cards[1]


def test_saved_results_are_shared_by_every_visitor_and_survive_a_restart(
    app: Flask, make_app: Callable[..., Flask]
) -> None:
    client = app.test_client()
    _predict(client, "fever, cough")
    _save(client)
    other_browser = app.test_client()  # no cookies, no pending result
    restarted = make_app().test_client()  # a new app on the same database file
    for visitor in (other_browser, restarted):
        assert CHIPS.findall(_text(visitor.get("/saved"))) == ["Fever", "Cough"]


def test_saved_snapshot_equals_the_server_result_that_was_shown(
    app: Flask, client: FlaskClient
) -> None:
    _predict(client, "fever, cough, wobbly")
    with client.session_transaction() as session:
        pending = session["last_result"]
    _save(client)
    [entry] = _stored(app)
    assert entry["symptoms"] == pending["symptoms"] == ["fever", "cough"]
    assert entry["predictions"] == pending["predictions"]


def test_saving_removes_the_pending_result_from_the_session(
    client: FlaskClient,
) -> None:
    _predict(client, "fever")
    _save(client)
    with client.session_transaction() as session:
        assert "last_result" not in session
    assert client.get("/results").status_code == 303  # nothing left to show


def test_saving_twice_does_not_create_a_duplicate(
    app: Flask, client: FlaskClient
) -> None:
    _predict(client, "fever")
    first, second = _save(client), _save(client)
    assert first.headers["Location"] == "/saved"
    assert second.status_code == 303 and second.headers["Location"] == "/"
    assert len(_stored(app)) == 1


def test_refreshing_the_saved_page_does_not_save_again(
    app: Flask, client: FlaskClient
) -> None:
    _predict(client, "fever")
    _save(client)
    for _ in range(3):
        assert client.get("/saved").status_code == 200
    assert len(_stored(app)) == 1


def test_save_with_nothing_pending_redirects_home_with_the_message(
    app: Flask, client: FlaskClient
) -> None:
    response = _save(client)
    assert response.status_code == 303
    assert response.headers["Location"] == "/"
    assert _flash(client.get("/")) == [ERR_NOTHING_TO_SAVE]
    assert _stored(app) == []


def test_the_nothing_to_save_message_is_shown_only_once(client: FlaskClient) -> None:
    _save(client)
    assert _flash(client.get("/")) == [ERR_NOTHING_TO_SAVE]
    assert _flash(client.get("/")) == []


def test_after_a_rejected_prediction_there_is_still_nothing_to_save(
    app: Flask, client: FlaskClient
) -> None:
    _predict(client, "xyzzy")
    assert _save(client).headers["Location"] == "/"
    assert _stored(app) == []


def test_save_does_not_accept_get(client: FlaskClient) -> None:
    assert client.get("/results/save").status_code == 405


def test_save_logs_the_id_and_counts_but_never_the_symptoms(
    client: FlaskClient, caplog: pytest.LogCaptureFixture
) -> None:
    _predict(client, "fever, cough")
    with caplog.at_level(logging.INFO):
        _save(client)
    assert "id=1" in caplog.text and "symptom_count=2" in caplog.text
    assert "fever" not in caplog.text.lower()
    assert "influenza" not in caplog.text.lower()


# --- tampered requests --------------------------------------------------------

TAMPERED_FIELDS = {
    "symptoms": ["hacked_symptom"],
    "symptoms_text": "hacked symptom",
    "condition": "Fake Disease",
    "confidence": "1.0",
    "predictions": '[{"condition": "Fake Disease", "confidence": 1.0}]',
    "created_at": "1999-01-01T00:00:00+00:00",
    "id": "999",
}


def test_save_ignores_tampered_form_fields(app: Flask, client: FlaskClient) -> None:
    _predict(client, "fever, cough")
    with client.session_transaction() as session:
        pending = session["last_result"]
    response = client.post("/results/save", data=TAMPERED_FIELDS)
    assert response.status_code == 303
    [entry] = _stored(app)
    assert entry["symptoms"] == ["fever", "cough"]
    assert entry["predictions"] == pending["predictions"]
    assert entry["created_at"].startswith(str(datetime.now(timezone.utc).year))
    assert entry["id"] == 1
    page = _text(client.get("/saved"))
    assert "Fake Disease" not in page and "Hacked" not in page


def test_save_ignores_a_tampered_query_string(app: Flask, client: FlaskClient) -> None:
    _predict(client, "fever")
    client.post("/results/save?symptoms=hacked&condition=Fake+Disease")
    assert [e["symptoms"] for e in _stored(app)] == [["fever"]]


def test_tampered_fields_cannot_create_a_result_when_nothing_is_pending(
    app: Flask, client: FlaskClient
) -> None:
    response = client.post("/results/save", data=TAMPERED_FIELDS)
    assert response.status_code == 303 and response.headers["Location"] == "/"
    assert _stored(app) == []


def test_a_forged_session_cookie_cannot_create_a_result(
    app: Flask, client: FlaskClient
) -> None:
    client.set_cookie("session", "forged.cookie.value")
    response = _save(client)
    assert response.headers["Location"] == "/"
    assert _stored(app) == []


def test_save_without_a_csrf_token_is_rejected_and_stores_nothing(
    make_app: Callable[..., Flask],
) -> None:
    app = make_app(WTF_CSRF_ENABLED=True)
    client = app.test_client()
    token = CSRF_FIELD.search(_text(client.get("/"))).group(1)
    client.post("/predict", data={"symptoms_text": "fever", "csrf_token": token})
    response = _save(client)
    assert response.status_code == 400 and ERR_CSRF in _text(response)
    assert _stored(app) == []
    token = CSRF_FIELD.search(_text(client.get("/results"))).group(1)
    ok = client.post("/results/save", data={"csrf_token": token})
    assert ok.status_code == 303 and len(_stored(app)) == 1


# --- SQL-injection-style and HTML-looking text --------------------------------


def test_injection_text_typed_into_the_form_is_never_stored(
    app: Flask, client: FlaskClient
) -> None:
    _predict(client, f"fever, {INJECTION}")
    _save(client)
    [entry] = _stored(app)
    assert entry["symptoms"] == ["fever"]  # unrecognised text is dropped, not saved
    assert client.get("/saved").status_code == 200


def test_injection_style_text_in_a_pending_result_is_stored_and_shown_as_text(
    app: Flask, client: FlaskClient
) -> None:
    nasty = [INJECTION, "<script>alert(1)</script>", '" onmouseover="x']
    with client.session_transaction() as session:
        session["last_result"] = {
            "symptoms": nasty,
            "unrecognized": [],
            "predictions": [
                {"condition": INJECTION, "confidence": 0.5},
                {"condition": "<b>bold</b>", "confidence": 0.25},
            ],
        }
    assert _save(client).status_code == 303
    [entry] = _stored(app)
    assert entry["symptoms"] == nasty  # stored exactly as given
    assert entry["predictions"][0]["condition"] == INJECTION

    page = _text(client.get("/saved"))
    assert "<script>alert" not in page and 'onmouseover="x' not in page
    assert "<b>bold</b>" not in page and "&lt;b&gt;bold&lt;/b&gt;" in page
    for text in nasty:
        # Jinja escapes the text; display_name only changes case and underscores.
        assert str(escape(text.replace("_", " ").capitalize())) in page
    assert str(escape(INJECTION)) in page

    # The table survived: another save and list still work.
    _predict(client, "fever")
    _save(client)
    assert len(_stored(app)) == 2


# --- database failures --------------------------------------------------------


def test_a_failed_save_keeps_the_results_and_lets_the_user_retry(
    app: Flask,
    client: FlaskClient,
    db_path: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _predict(client, "fever, cough")
    app.config["DATABASE_PATH"] = str(tmp_path)  # a folder: sqlite cannot open it
    with caplog.at_level(logging.INFO):
        response = _save(client)
    page = _text(response)
    assert response.status_code == 500
    assert ERR_SAVE_FAILED in _alert(response)
    assert len(PERCENTS.findall(page)) == 5  # the results are still on screen
    assert ">Save result</button>" in page  # and Save can be pressed again
    assert any(r.levelno == logging.ERROR and r.exc_info for r in caplog.records)
    assert "fever" not in caplog.text.lower()
    assert "sqlite" not in page.lower() and "Traceback" not in page
    assert str(tmp_path) not in page

    app.config["DATABASE_PATH"] = db_path  # the problem is fixed
    assert _save(client).headers["Location"] == "/saved"
    assert len(_stored(app)) == 1


def test_a_failed_save_stores_nothing_and_keeps_the_pending_result(
    app: Flask, client: FlaskClient, tmp_path: Path
) -> None:
    _predict(client, "fever")
    app.config["DATABASE_PATH"] = str(tmp_path)
    _save(client)
    with client.session_transaction() as session:
        assert session["last_result"]["symptoms"] == ["fever"]


def test_an_unreadable_database_shows_a_friendly_500_on_the_saved_page(
    app: Flask, client: FlaskClient, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    app.config["DATABASE_PATH"] = str(tmp_path)
    with caplog.at_level(logging.ERROR):
        response = client.get("/saved")
    page = _text(response)
    assert response.status_code == 500
    assert ERR_SERVER in page
    assert "sqlite" not in page.lower() and "Traceback" not in page
    assert str(tmp_path) not in page
    assert any(r.levelno == logging.ERROR for r in caplog.records)


# --- the timestamp filter -----------------------------------------------------


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        ("2026-12-06T19:30:00+00:00", "6 Dec 2026, 19:30 UTC"),
        ("2026-01-05T09:05:00+00:00", "5 Jan 2026, 09:05 UTC"),
        ("2026-12-31T23:59:59+00:00", "31 Dec 2026, 23:59 UTC"),
        ("2026-12-06T19:30:00+05:30", "6 Dec 2026, 14:00 UTC"),
    ],
)
def test_format_timestamp_shows_day_month_year_and_utc_time(
    stored: str, expected: str
) -> None:
    assert format_timestamp(stored) == expected


# --- request size limit (413) -------------------------------------------------


def _form_body(text: str) -> bytes:
    """What a browser sends for the home form with only the text field filled."""
    return urlencode({"symptoms_text": text}).encode()


def _post_raw(client: FlaskClient, path: str, body: bytes) -> TestResponse:
    return client.post(
        path, data=body, content_type="application/x-www-form-urlencoded"
    )


@pytest.mark.parametrize("csrf_enabled", [True, False])
def test_oversized_post_is_rejected_with_413_and_the_friendly_page(
    make_app: Callable[..., Flask], csrf_enabled: bool
) -> None:
    client = make_app(WTF_CSRF_ENABLED=csrf_enabled).test_client()
    response = _post_raw(client, "/predict", _form_body("fever," * 200_000))
    page = _text(response)
    assert response.status_code == 413
    assert ERR_INPUT_TOO_LONG in page
    assert "Traceback" not in page and "RequestEntityTooLarge" not in page
    assert 'href="/"' in page  # the way back


def test_oversized_post_carries_the_security_headers(client: FlaskClient) -> None:
    response = _post_raw(client, "/predict", _form_body("x" * 100_000))
    assert response.status_code == 413
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value


def test_oversized_post_never_reaches_the_parser_or_the_model(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def must_not_run(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("an oversized request must not be processed")

    monkeypatch.setattr("app.routes.parse_symptoms", must_not_run)
    monkeypatch.setattr("app.routes.predict_conditions", must_not_run)
    assert _post_raw(client, "/predict", _form_body("x" * 100_000)).status_code == 413


def test_oversized_post_stores_nothing_and_leaves_no_pending_result(
    app: Flask, client: FlaskClient
) -> None:
    _post_raw(client, "/predict", _form_body("fever " * 50_000))
    with client.session_transaction() as session:
        assert "last_result" not in session
    assert _stored(app) == []


def test_oversized_post_is_logged_with_its_size_but_not_its_content(
    client: FlaskClient, caplog: pytest.LogCaptureFixture
) -> None:
    secret = "very_private_symptom_marker"
    with caplog.at_level(logging.INFO):
        _post_raw(client, "/predict", _form_body(secret * 5_000))
    assert "oversized request" in caplog.text and "content_length=" in caplog.text
    assert secret not in caplog.text


def test_the_body_limit_is_inclusive(app: Flask, client: FlaskClient) -> None:
    limit = app.config["MAX_CONTENT_LENGTH"]
    assert limit == MAX_REQUEST_BYTES
    prefix = len(_form_body(""))
    at_limit = _post_raw(client, "/predict", _form_body("x" * (limit - prefix)))
    over = _post_raw(client, "/predict", _form_body("x" * (limit - prefix + 1)))
    assert len(_form_body("x" * (limit - prefix))) == limit
    assert at_limit.status_code == 400  # read, then rejected by the 500-character rule
    assert over.status_code == 413


def test_the_largest_legitimate_form_fits_well_inside_the_limit(
    client: FlaskClient,
) -> None:
    # 500 characters is the input limit; 3-byte characters URL-encode the largest.
    body = urlencode(
        {
            "symptoms_text": "头" * 480,
            "symptoms": list(SYMPTOMS)[:20],
            "csrf_token": "x" * 100,
        },
        doseq=True,
    ).encode()
    assert len(body) < MAX_REQUEST_BYTES // 2
    assert _post_raw(client, "/predict", body).status_code != 413


def test_get_requests_are_not_affected_by_the_body_limit(client: FlaskClient) -> None:
    assert client.get("/").status_code == 200
    assert client.get("/saved").status_code == 200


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


def test_importing_run_py_does_not_start_a_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def must_not_run(self: Flask, **kwargs: Any) -> None:
        raise AssertionError("importing run.py must not start the server")

    monkeypatch.setattr(Flask, "run", must_not_run)
    namespace = runpy.run_path(str(RUN_PY), run_name="run")  # not "__main__"
    assert isinstance(namespace["flask_app"], Flask)


@pytest.mark.parametrize("csrf_enabled", [True, False])
@pytest.mark.parametrize("size", [100, 50_000, 2_000_000])
def test_chunked_bodies_without_a_declared_size_are_refused_with_413(
    make_app: Callable[..., Flask], csrf_enabled: bool, size: int
) -> None:
    """Without Content-Length Werkzeug would cut the body at the limit and carry on."""
    client = make_app(WTF_CSRF_ENABLED=csrf_enabled).test_client()
    body = urlencode({"symptoms_text": "x" * size}).encode()
    response = client.post(
        "/predict",
        input_stream=io.BytesIO(body),  # no Content-Length is added for a stream
        content_type="application/x-www-form-urlencoded",
        headers={"Transfer-Encoding": "chunked"},
        environ_overrides={"wsgi.input_terminated": True},
    )
    assert response.status_code == 413
    assert ERR_INPUT_TOO_LONG in _text(response)


def test_a_normal_form_post_still_declares_its_size_and_works(
    client: FlaskClient,
) -> None:
    response = _post_raw(client, "/predict", _form_body("fever, cough"))
    assert response.status_code == 303
