"""Train, compare and evaluate the symptom classifier (seeded and reproducible).

Run with: python -m ml.train

Steps: stratified 80/20 split -> 5-fold cross-validation of three candidate
models on the training part -> pick the best -> fit it -> evaluate ONCE on the
held-out test part -> save the model and the metrics.
"""

import json
import logging
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import ClassifierMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    top_k_accuracy_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import BernoulliNB

from ml.generate_dataset import DATASET_PATH, TARGET_COLUMN

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "model.joblib"
METRICS_PATH = ROOT / "models" / "metrics.json"

RANDOM_STATE = 42
TEST_SIZE = 0.2
CV_FOLDS = 5
TOP_K = 3
DECIMALS = 4

METRICS_NOTE = (
    "Metrics come from a synthetic dataset generated from illustrative "
    "profiles. They say nothing about real-world accuracy."
)


def candidate_models() -> dict[str, ClassifierMixin]:
    """Return the candidates, listed from simplest to most complex.

    The order matters: on a tie in cross-validation accuracy the simpler
    (earlier) model wins.
    """
    return {
        "BernoulliNB": BernoulliNB(),
        "LogisticRegression": LogisticRegression(max_iter=1000),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=100, random_state=RANDOM_STATE
        ),
    }


def load_dataset(path: Path) -> tuple[list[str], np.ndarray, np.ndarray]:
    """Read the CSV; return (symptom names in column order, features, labels)."""
    frame = pd.read_csv(path)
    symptoms = [column for column in frame.columns if column != TARGET_COLUMN]
    # Plain arrays (not DataFrames) so predict() later accepts a bare vector
    # without scikit-learn complaining about missing feature names.
    return symptoms, frame[symptoms].to_numpy(), frame[TARGET_COLUMN].to_numpy()


def _rounded(value: float) -> float:
    """Convert a NumPy number to a plain, rounded float for JSON."""
    return round(float(value), DECIMALS)


def compare_candidates(
    features: np.ndarray, labels: np.ndarray
) -> dict[str, dict[str, float]]:
    """Cross-validate every candidate on the training data; return mean and std."""
    folds = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    results = {}
    for name, model in candidate_models().items():
        scores = cross_val_score(model, features, labels, cv=folds, scoring="accuracy")
        results[name] = {
            "mean_accuracy": _rounded(scores.mean()),
            "std_accuracy": _rounded(scores.std()),
        }
    return results


def select_model_name(cv_results: dict[str, dict[str, float]]) -> str:
    """Pick the highest mean CV accuracy; ties go to the simpler (earlier) model."""
    best = None
    for name in candidate_models():
        # Strictly greater, so an equal score never displaces the simpler model.
        if best is None or (
            cv_results[name]["mean_accuracy"] > cv_results[best]["mean_accuracy"]
        ):
            best = name
    return best


def per_class_metrics(
    labels: np.ndarray, predicted: np.ndarray, classes: np.ndarray
) -> dict[str, dict[str, float]]:
    """Precision, recall, F1 and support for each condition."""
    report = classification_report(labels, predicted, output_dict=True, zero_division=0)
    return {
        str(name): {
            "precision": _rounded(report[name]["precision"]),
            "recall": _rounded(report[name]["recall"]),
            "f1": _rounded(report[name]["f1-score"]),
            "support": int(report[name]["support"]),
        }
        for name in classes
    }


def evaluate(
    model: ClassifierMixin, features: np.ndarray, labels: np.ndarray
) -> dict[str, object]:
    """Score a fitted model on held-out data."""
    classes = model.classes_
    probabilities = model.predict_proba(features)
    predicted = classes[probabilities.argmax(axis=1)]
    top3 = top_k_accuracy_score(labels, probabilities, k=TOP_K, labels=classes)
    return {
        "accuracy": _rounded(accuracy_score(labels, predicted)),
        "top3_accuracy": _rounded(top3),
        "macro_f1": _rounded(f1_score(labels, predicted, average="macro")),
        "per_class": per_class_metrics(labels, predicted, classes),
        "confusion_matrix": {
            "labels": [str(name) for name in classes],
            "matrix": confusion_matrix(labels, predicted, labels=classes).tolist(),
        },
    }


def save_artifact(
    model: ClassifierMixin,
    symptoms: list[str],
    model_name: str,
    n_rows: int,
    path: Path,
) -> None:
    """Save the model with its vocabulary so app and model never disagree."""
    artifact = {
        "model": model,
        "symptoms": symptoms,
        "conditions": [str(name) for name in model.classes_],
        # No timestamp on purpose: it would make two identical runs differ.
        "metadata": {
            "model_name": model_name,
            "seed": RANDOM_STATE,
            "n_rows": n_rows,
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, path)


def save_metrics(metrics: dict[str, object], path: Path) -> None:
    """Write the metrics as JSON with "\\n" line endings on every OS."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def train(
    dataset_path: Path = DATASET_PATH,
    model_path: Path = MODEL_PATH,
    metrics_path: Path = METRICS_PATH,
) -> dict[str, object]:
    """Run the whole pipeline, write both artifacts and return the metrics."""
    symptoms, features, labels = load_dataset(dataset_path)
    x_train, x_test, y_train, y_test = train_test_split(
        features,
        labels,
        test_size=TEST_SIZE,
        stratify=labels,
        random_state=RANDOM_STATE,
    )
    cv_results = compare_candidates(x_train, y_train)
    selected = select_model_name(cv_results)
    # The model that is evaluated is the model that ships (not refit on all data).
    model = candidate_models()[selected].fit(x_train, y_train)
    metrics = {
        "note": METRICS_NOTE,
        "seed": RANDOM_STATE,
        "n_rows": len(labels),
        "n_train": len(y_train),
        "n_test": len(y_test),
        "cv_comparison": cv_results,
        "selected_model": selected,
        "test": evaluate(model, x_test, y_test),
    }
    save_artifact(model, symptoms, selected, len(labels), model_path)
    save_metrics(metrics, metrics_path)
    return metrics


def main() -> None:
    """Command-line entry point: train and log a short summary."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    metrics = train()
    for name, result in metrics["cv_comparison"].items():
        logger.info("CV  %-24s %.4f +/- %.4f", name, *result.values())
    test = metrics["test"]
    logger.info("Selected: %s", metrics["selected_model"])
    logger.info(
        "Test accuracy %.4f | top-3 %.4f | macro-F1 %.4f",
        test["accuracy"],
        test["top3_accuracy"],
        test["macro_f1"],
    )


if __name__ == "__main__":
    main()
