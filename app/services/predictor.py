"""Load the trained model and turn a symptom list into ranked predictions.

Pure Python plus NumPy, with no Flask imports. Failures are raised as the typed
exceptions below; the route layer maps them to messages and HTTP codes.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.config import TOP_K

logger = logging.getLogger(__name__)

_ARTIFACT_KEYS = {"model", "symptoms", "conditions", "metadata"}


class PredictionError(Exception):
    """Base class: a prediction could not be made."""


class NoRecognizedSymptomsError(PredictionError):
    """None of the given symptoms exist in the model's vocabulary."""


class ModelUnavailableError(PredictionError):
    """The model file is missing, unreadable or not what we expect."""


@dataclass(frozen=True)
class Prediction:
    """One ranked condition. Confidence is the model's probability (0 to 1)."""

    condition: str
    confidence: float


@dataclass(frozen=True)
class ModelBundle:
    """The trained model together with the vocabulary it was trained on."""

    model: Any
    symptoms: list[str]
    conditions: list[str]
    metadata: dict[str, Any]


def _bundle_from_artifact(artifact: object) -> ModelBundle:
    """Check the loaded object has the shape train.py writes; build the bundle."""
    if not isinstance(artifact, dict) or not _ARTIFACT_KEYS <= artifact.keys():
        raise ModelUnavailableError("model file has an unexpected structure")
    model = artifact["model"]
    symptoms = list(artifact["symptoms"])
    conditions = list(artifact["conditions"])
    has_proba = callable(getattr(model, "predict_proba", None))
    if not (has_proba and symptoms and conditions):
        raise ModelUnavailableError("model file is incomplete")
    if list(getattr(model, "classes_", [])) != conditions:
        raise ModelUnavailableError("model classes do not match the condition list")
    return ModelBundle(model, symptoms, conditions, dict(artifact["metadata"]))


def _read_bundle(path: Path) -> ModelBundle:
    """Read and validate the model file; raise ModelUnavailableError on any problem."""
    if not path.is_file():
        raise ModelUnavailableError(f"model file not found: {path}")
    try:
        # joblib uses pickle, which is only safe for files we generated ourselves.
        # The path comes from our own config; the app never loads uploaded files.
        artifact = joblib.load(path)
    except Exception as exc:  # unpickling can fail in many different ways
        raise ModelUnavailableError(f"model file could not be read: {path}") from exc
    return _bundle_from_artifact(artifact)


def load_model_bundle(path: Path | str) -> ModelBundle:
    """Load the trained model artifact.

    Raises:
        ModelUnavailableError: If the file is missing, corrupt or malformed.
            The failure is logged here, with its stack trace.
    """
    try:
        return _read_bundle(Path(path))
    except ModelUnavailableError:
        logger.error("Model could not be loaded", exc_info=True)
        raise


def build_vector(vocabulary: Sequence[str], symptoms: Sequence[str]) -> np.ndarray:
    """Return a 1 x N row of 0/1 flags in vocabulary order; unknown ones are skipped."""
    present = set(symptoms)
    return np.array([[1 if name in present else 0 for name in vocabulary]])


def rank_predictions(
    conditions: Sequence[str], probabilities: np.ndarray, top_k: int
) -> list[Prediction]:
    """Return the top_k conditions, most likely first (ties keep model order)."""
    order = np.argsort(-probabilities, kind="stable")[:top_k]
    # Clamp: float rounding can push a probability a hair outside [0, 1].
    return [
        Prediction(conditions[i], min(1.0, max(0.0, float(probabilities[i]))))
        for i in order
    ]


def predict_conditions(
    bundle: ModelBundle, symptoms: Sequence[str], top_k: int = TOP_K
) -> list[Prediction]:
    """Rank the most likely conditions for a list of symptom keys.

    Args:
        bundle: The loaded model and vocabulary.
        symptoms: Symptom keys (already matched to the vocabulary).
        top_k: How many conditions to return.

    Raises:
        NoRecognizedSymptomsError: If none of the symptoms are in the vocabulary.
        PredictionError: For any other failure while predicting.
    """
    vector = build_vector(bundle.symptoms, symptoms)
    if not vector.any():
        # Count only: symptom text is health data and is never logged.
        logger.info("No recognised symptoms in request, count=%d", len(symptoms))
        raise NoRecognizedSymptomsError("none of the symptoms are in the vocabulary")
    try:
        probabilities = bundle.model.predict_proba(vector)[0]
        return rank_predictions(bundle.conditions, probabilities, top_k)
    except Exception as exc:  # any model failure becomes one typed error
        logger.error("Prediction failed", exc_info=True)
        raise PredictionError("prediction failed") from exc
