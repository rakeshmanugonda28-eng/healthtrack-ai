"""Train the symptom model: compare 3 models, keep the best, save it.

Run with: python -m ml.train

Steps: load the data -> split 80/20 -> compare 3 models with 5-fold
cross-validation (training rows only) -> pick the best -> fit it -> test it
once on the held-out rows -> save the model and the metrics.
"""

import json
import logging
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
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
SEED = 42

NOTE = (
    "Metrics come from a synthetic dataset generated from illustrative "
    "profiles. They say nothing about real-world accuracy."
)


def candidate_models():
    """The 3 models to compare, simplest first (a tie goes to the earlier one)."""
    return {
        "BernoulliNB": BernoulliNB(),
        "LogisticRegression": LogisticRegression(max_iter=1000),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=100, random_state=SEED
        ),
    }


def select_model_name(cv_results):
    """Return the name with the highest mean CV accuracy; a tie keeps the simpler."""
    best = None
    for name in candidate_models():
        if best is None or (
            cv_results[name]["mean_accuracy"] > cv_results[best]["mean_accuracy"]
        ):
            best = name
    return best


def train(dataset_path=DATASET_PATH, model_path=MODEL_PATH, metrics_path=METRICS_PATH):
    """Run all the steps, write model.joblib and metrics.json, return the metrics."""
    # 1. Load the data (plain arrays, so predict() accepts a bare vector).
    data = pd.read_csv(dataset_path)
    symptoms = [column for column in data.columns if column != TARGET_COLUMN]
    x = data[symptoms].to_numpy()
    y = data[TARGET_COLUMN].to_numpy()

    # 2. Split: 80% to learn from, 20% kept hidden for the final test.
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, stratify=y, random_state=SEED
    )

    # 3. Compare the 3 models with 5-fold cross-validation on the training rows.
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    cv_results = {}
    for name, model in candidate_models().items():
        scores = cross_val_score(model, x_train, y_train, cv=folds, scoring="accuracy")
        cv_results[name] = {
            "mean_accuracy": round(float(scores.mean()), 4),
            "std_accuracy": round(float(scores.std()), 4),
        }

    # 4. Pick the best model and train it (this .fit is the actual training).
    selected = select_model_name(cv_results)
    model = candidate_models()[selected].fit(x_train, y_train)

    # 5. Test it once on the hidden 20%.
    classes = model.classes_
    probabilities = model.predict_proba(x_test)
    predicted = classes[probabilities.argmax(axis=1)]
    report = classification_report(y_test, predicted, output_dict=True, zero_division=0)
    metrics = {
        "note": NOTE,
        "seed": SEED,
        "n_rows": len(y),
        "n_train": len(y_train),
        "n_test": len(y_test),
        "cv_comparison": cv_results,
        "selected_model": selected,
        "test": {
            "accuracy": round(float((predicted == y_test).mean()), 4),
            "top3_accuracy": round(
                float(top_k_accuracy_score(y_test, probabilities, k=3, labels=classes)),
                4,
            ),
            "macro_f1": round(float(f1_score(y_test, predicted, average="macro")), 4),
            "per_class": {
                str(name): {
                    "precision": round(float(report[name]["precision"]), 4),
                    "recall": round(float(report[name]["recall"]), 4),
                    "f1": round(float(report[name]["f1-score"]), 4),
                    "support": int(report[name]["support"]),
                }
                for name in classes
            },
            "confusion_matrix": {
                "labels": [str(name) for name in classes],
                "matrix": confusion_matrix(y_test, predicted, labels=classes).tolist(),
            },
        },
    }

    # 6. Save the model together with its symptom list, and save the metrics.
    # No timestamp on purpose: it would make two identical runs differ.
    artifact = {
        "model": model,
        "symptoms": symptoms,
        "conditions": [str(name) for name in classes],
        "metadata": {"model_name": selected, "seed": SEED, "n_rows": len(y)},
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return metrics


def main():
    """Command-line entry point: train and print a short summary."""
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
