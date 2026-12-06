"""Guard tests for user-facing messages.

This is the one place the assignment's two messages are written out as literals,
so a careless edit to app/messages.py cannot silently break the requirement.
"""

from pathlib import Path

from app import messages

APP_DIR = Path(__file__).resolve().parents[1] / "app"

NO_SYMPTOMS_LITERAL = "Please enter at least one symptom"
PREDICTION_UNAVAILABLE_LITERAL = "Unable to predict conditions at this time"


def test_no_symptoms_message_matches_assignment_literal() -> None:
    assert messages.ERR_NO_SYMPTOMS == NO_SYMPTOMS_LITERAL


def test_prediction_unavailable_message_matches_assignment_literal() -> None:
    assert messages.ERR_PREDICTION_UNAVAILABLE == PREDICTION_UNAVAILABLE_LITERAL


def test_assignment_messages_have_no_trailing_full_stop() -> None:
    assert not messages.ERR_NO_SYMPTOMS.endswith(".")
    assert not messages.ERR_PREDICTION_UNAVAILABLE.endswith(".")


def test_other_messages_match_documented_text() -> None:
    assert messages.ERR_INPUT_TOO_LONG == (
        "Your input is too long. Please list up to 20 short symptoms."
    )
    assert messages.ERR_NOTHING_TO_SAVE == (
        "There is no result to save. Please check your symptoms first."
    )
    assert messages.ERR_SAVE_FAILED == (
        "We could not save your result. Please try again."
    )
    assert messages.DISCLAIMER == (
        "HealthTrack AI is a demonstration project, not medical advice. "
        "Please consult a healthcare provider."
    )


def test_assignment_messages_are_defined_only_in_messages_module() -> None:
    sources = [
        path
        for path in APP_DIR.rglob("*")
        if path.suffix in {".py", ".html"} and path.name != "messages.py"
    ]
    for path in sources:
        text = path.read_text(encoding="utf-8")
        assert NO_SYMPTOMS_LITERAL not in text, path.name
        assert PREDICTION_UNAVAILABLE_LITERAL not in text, path.name
