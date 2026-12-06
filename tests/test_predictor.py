"""Tests for loading the model and ranking predictions."""

import ast
import logging
import time
from pathlib import Path

import joblib
import numpy as np
import pytest

from app.config import TOP_K
from app.services.predictor import (
    ModelBundle,
    ModelUnavailableError,
    NoRecognizedSymptomsError,
    Prediction,
    PredictionError,
    build_vector,
    load_model_bundle,
    predict_conditions,
    rank_predictions,
)
from app.services.symptoms import match_symptoms, parse_symptoms
from ml.profiles import CONDITIONS, SYMPTOMS
from ml.train import MODEL_PATH

SERVICES_DIR = Path(__file__).resolve().parents[1] / "app" / "services"


class ExplodingModel:
    """Stand-in model whose predict_proba always fails."""

    classes_ = ["A", "B"]

    def predict_proba(self, features: np.ndarray) -> np.ndarray:
        raise RuntimeError("boom")


def _symptoms_to_predictions(bundle: ModelBundle, text: str) -> list[Prediction]:
    """Run the same steps the route will: parse, match, predict."""
    matched = match_symptoms(parse_symptoms(text), bundle.symptoms)
    return predict_conditions(bundle, matched.recognized)


# --- ranking ------------------------------------------------------------------


def test_predict_returns_top_five_for_fever_and_cough(
    model_bundle: ModelBundle,
) -> None:
    predictions = _symptoms_to_predictions(model_bundle, "fever, cough")
    assert len(predictions) == TOP_K == 5


def test_predict_sorts_most_likely_first(model_bundle: ModelBundle) -> None:
    predictions = _symptoms_to_predictions(model_bundle, "fever, cough")
    confidences = [p.confidence for p in predictions]
    assert confidences == sorted(confidences, reverse=True)


def test_predict_confidences_are_probabilities_that_sum_to_at_most_one(
    model_bundle: ModelBundle,
) -> None:
    for text in ("fever, cough", "burning_urination", "headache, light_sensitivity"):
        predictions = predict_conditions(model_bundle, parse_symptoms(text), top_k=10)
        assert all(0.0 <= p.confidence <= 1.0 for p in predictions), text
        assert sum(p.confidence for p in predictions) == pytest.approx(1.0)


def test_predict_returns_unique_known_conditions(model_bundle: ModelBundle) -> None:
    predictions = _symptoms_to_predictions(model_bundle, "fever, cough")
    names = [p.condition for p in predictions]
    assert len(set(names)) == len(names)
    assert set(names) <= set(CONDITIONS)


def test_predict_returns_at_least_three_conditions(model_bundle: ModelBundle) -> None:
    assert len(predict_conditions(model_bundle, ["fever"], top_k=3)) == 3
    assert len(predict_conditions(model_bundle, ["fever"])) >= 3


def test_predict_respects_top_k(model_bundle: ModelBundle) -> None:
    assert len(predict_conditions(model_bundle, ["fever"], top_k=1)) == 1
    assert len(predict_conditions(model_bundle, ["fever"], top_k=10)) == 10


def test_predict_is_deterministic(model_bundle: ModelBundle) -> None:
    first = _symptoms_to_predictions(model_bundle, "fever, cough")
    second = _symptoms_to_predictions(model_bundle, "fever, cough")
    assert first == second


def test_predict_ranks_urinary_tract_infection_first_for_burning_urination(
    model_bundle: ModelBundle,
) -> None:
    top = _symptoms_to_predictions(model_bundle, "burning_urination")[0]
    assert top.condition == "Urinary Tract Infection"


def test_predict_ranks_migraine_first_for_headache_and_light_sensitivity(
    model_bundle: ModelBundle,
) -> None:
    top = _symptoms_to_predictions(model_bundle, "headache, light_sensitivity")[0]
    assert top.condition == "Migraine"


def test_predict_ignores_unknown_symptoms_when_a_known_one_is_present(
    model_bundle: ModelBundle,
) -> None:
    with_unknown = predict_conditions(model_bundle, ["fever", "xyzzy"])
    assert with_unknown == predict_conditions(model_bundle, ["fever"])


def test_predict_is_fast_after_the_model_is_loaded(model_bundle: ModelBundle) -> None:
    predict_conditions(model_bundle, ["fever"])  # warm-up
    start = time.perf_counter()
    predict_conditions(model_bundle, ["fever", "cough"])
    assert time.perf_counter() - start < 0.5  # PRD NFR-1


# --- failure paths ------------------------------------------------------------


def test_predict_rejects_symptoms_outside_the_vocabulary(
    model_bundle: ModelBundle,
) -> None:
    with pytest.raises(NoRecognizedSymptomsError):
        predict_conditions(model_bundle, ["xyzzy", "qwerty"])


def test_predict_rejects_an_empty_symptom_list(model_bundle: ModelBundle) -> None:
    with pytest.raises(NoRecognizedSymptomsError):
        predict_conditions(model_bundle, [])


def test_predict_wraps_a_model_failure_in_prediction_error() -> None:
    bundle = ModelBundle(ExplodingModel(), ["fever", "cough"], ["A", "B"], {})
    with pytest.raises(PredictionError) as info:
        predict_conditions(bundle, ["fever"])
    assert not isinstance(info.value, NoRecognizedSymptomsError)
    assert isinstance(info.value.__cause__, RuntimeError)


def test_typed_errors_share_the_prediction_error_base() -> None:
    assert issubclass(NoRecognizedSymptomsError, PredictionError)
    assert issubclass(ModelUnavailableError, PredictionError)


def test_predict_does_not_log_symptom_text(
    model_bundle: ModelBundle, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO), pytest.raises(NoRecognizedSymptomsError):
        predict_conditions(model_bundle, ["secret_symptom_text"])
    assert "count=1" in caplog.text
    assert "secret_symptom_text" not in caplog.text


# --- loading the model --------------------------------------------------------


def test_load_model_bundle_reads_the_committed_model(model_bundle: ModelBundle) -> None:
    assert model_bundle.symptoms == list(SYMPTOMS)
    assert sorted(model_bundle.conditions) == sorted(CONDITIONS)
    assert model_bundle.metadata["seed"] == 42


def test_load_model_bundle_accepts_a_string_path() -> None:
    assert load_model_bundle(str(MODEL_PATH)).symptoms == list(SYMPTOMS)


def test_load_model_bundle_rejects_a_missing_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR), pytest.raises(ModelUnavailableError):
        load_model_bundle(tmp_path / "missing.joblib")
    assert any(r.levelno == logging.ERROR and r.exc_info for r in caplog.records)


def test_load_model_bundle_rejects_a_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / "model.joblib"
    path.write_bytes(b"this is not a model")
    with pytest.raises(ModelUnavailableError):
        load_model_bundle(path)


@pytest.mark.parametrize("contents", [[1, 2, 3], {"model": 1}, "text"])
def test_load_model_bundle_rejects_an_unexpected_structure(
    tmp_path: Path, contents: object
) -> None:
    path = tmp_path / "model.joblib"
    joblib.dump(contents, path)
    with pytest.raises(ModelUnavailableError):
        load_model_bundle(path)


class NoProbabilityModel:
    """Stand-in model with matching classes but no predict_proba."""

    classes_ = ["A", "B"]


@pytest.mark.parametrize(
    ("field", "value"),
    [("model", NoProbabilityModel()), ("symptoms", []), ("conditions", [])],
)
def test_load_model_bundle_rejects_an_incomplete_artifact(
    tmp_path: Path, field: str, value: object
) -> None:
    artifact = joblib.load(MODEL_PATH)
    artifact[field] = value
    path = tmp_path / "model.joblib"
    joblib.dump(artifact, path)
    with pytest.raises(ModelUnavailableError, match="incomplete"):
        load_model_bundle(path)


def test_load_model_bundle_rejects_classes_that_do_not_match_conditions(
    tmp_path: Path,
) -> None:
    artifact = joblib.load(MODEL_PATH)
    artifact["conditions"] = list(reversed(artifact["conditions"]))
    path = tmp_path / "model.joblib"
    joblib.dump(artifact, path)
    with pytest.raises(ModelUnavailableError):
        load_model_bundle(path)


# --- helpers ------------------------------------------------------------------


def test_build_vector_follows_vocabulary_order() -> None:
    vector = build_vector(["a", "b", "c"], ["c", "a"])
    assert vector.tolist() == [[1, 0, 1]]


def test_build_vector_skips_unknown_symptoms() -> None:
    assert build_vector(["a", "b"], ["zzz"]).tolist() == [[0, 0]]


def test_rank_predictions_keeps_model_order_on_ties() -> None:
    ranked = rank_predictions(["A", "B", "C"], np.array([0.2, 0.4, 0.4]), top_k=3)
    assert [p.condition for p in ranked] == ["B", "C", "A"]


def test_rank_predictions_clamps_float_noise_into_zero_to_one() -> None:
    ranked = rank_predictions(["A", "B"], np.array([1.0000000000000002, -1e-17]), 2)
    assert [p.confidence for p in ranked] == [1.0, 0.0]


# --- architecture -------------------------------------------------------------


def test_services_do_not_import_flask() -> None:
    for path in SERVICES_DIR.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert not any(n.split(".")[0] == "flask" for n in names), path.name
