"""Tests for the offline ML pipeline: profiles, dataset generation and training."""

import json
import logging
from pathlib import Path
from typing import Any, NamedTuple

import joblib
import pandas as pd
import pytest

from ml import generate_dataset
from ml import train as train_module
from ml.generate_dataset import (
    DATASET_PATH,
    ROWS_PER_CONDITION,
    TARGET_COLUMN,
    build_dataset,
    write_dataset,
)
from ml.profiles import (
    CONDITIONS,
    CORE_COUNT_RANGE,
    CORE_PROBABILITY_RANGE,
    OCCASIONAL_PROBABILITY_RANGE,
    PROFILES,
    SYMPTOMS,
    symptom_probabilities,
)
from ml.train import METRICS_PATH, MODEL_PATH, select_model_name, train

# Written as literals on purpose: raising the bar must be a deliberate edit here,
# and the thresholds must never be lowered to make training pass.
MIN_TOP1_ACCURACY = 0.70
MIN_TOP3_ACCURACY = 0.90

CANDIDATE_NAMES = {"BernoulliNB", "LogisticRegression", "RandomForestClassifier"}


class TrainedRun(NamedTuple):
    """Where one training run wrote its files, and the metrics it returned."""

    folder: Path
    metrics: dict


@pytest.fixture(scope="module")
def trained_run(tmp_path_factory: pytest.TempPathFactory) -> TrainedRun:
    """Generate a dataset and train once, in a temp folder."""
    folder = tmp_path_factory.mktemp("pipeline")
    dataset_path = folder / "dataset.csv"
    write_dataset(dataset_path)
    metrics = train(dataset_path, folder / "model.joblib", folder / "metrics.json")
    return TrainedRun(folder, metrics)


# --- profiles -----------------------------------------------------------------


def test_profiles_define_ten_conditions_and_26_symptoms() -> None:
    assert len(CONDITIONS) == 10
    assert len(SYMPTOMS) == 26
    assert len(set(SYMPTOMS)) == 26


def test_profiles_use_only_vocabulary_symptoms() -> None:
    for profile in PROFILES.values():
        assert set(profile.core) <= set(SYMPTOMS)
        assert set(profile.occasional) <= set(SYMPTOMS)


def test_profiles_follow_documented_ranges() -> None:
    low_count, high_count = CORE_COUNT_RANGE
    for name, profile in PROFILES.items():
        assert low_count <= len(profile.core) <= high_count, name
        for probability in profile.core.values():
            assert CORE_PROBABILITY_RANGE[0] <= probability <= CORE_PROBABILITY_RANGE[1]
        for probability in profile.occasional.values():
            low, high = OCCASIONAL_PROBABILITY_RANGE
            assert low <= probability <= high


def test_every_symptom_is_used_by_some_profile() -> None:
    used = set()
    for profile in PROFILES.values():
        used |= set(profile.core) | set(profile.occasional)
    assert used == set(SYMPTOMS)


def test_symptom_probabilities_follow_vocabulary_order() -> None:
    probabilities = symptom_probabilities("Migraine")
    assert len(probabilities) == len(SYMPTOMS)
    assert probabilities[SYMPTOMS.index("headache")] == 0.90


# --- dataset generation -------------------------------------------------------


def test_dataset_generation_is_deterministic() -> None:
    pd.testing.assert_frame_equal(build_dataset(), build_dataset())


def test_dataset_changes_with_a_different_seed() -> None:
    assert not build_dataset(seed=1).equals(build_dataset(seed=2))


def test_dataset_has_expected_columns_and_balanced_classes() -> None:
    frame = build_dataset()
    assert list(frame.columns) == [*SYMPTOMS, TARGET_COLUMN]
    assert len(frame) == len(CONDITIONS) * ROWS_PER_CONDITION
    assert set(frame[TARGET_COLUMN].value_counts()) == {ROWS_PER_CONDITION}


def test_dataset_symptom_columns_are_binary() -> None:
    frame = build_dataset()
    assert frame[list(SYMPTOMS)].isin([0, 1]).all().all()


def test_dataset_has_no_all_zero_rows() -> None:
    frame = build_dataset()
    assert (frame[list(SYMPTOMS)].sum(axis=1) >= 1).all()


def test_dataset_csv_uses_unix_line_endings(tmp_path: Path) -> None:
    path = tmp_path / "dataset.csv"
    write_dataset(path)
    assert b"\r\n" not in path.read_bytes()


def test_committed_dataset_matches_generator() -> None:
    committed = pd.read_csv(DATASET_PATH)
    pd.testing.assert_frame_equal(committed, build_dataset(), check_dtype=False)


# --- model selection rule -----------------------------------------------------


def _cv_results(nb: float, lr: float, rf: float) -> dict:
    scores = {"BernoulliNB": nb, "LogisticRegression": lr, "RandomForestClassifier": rf}
    return {name: {"mean_accuracy": value} for name, value in scores.items()}


@pytest.mark.parametrize(
    ("nb", "lr", "rf", "expected"),
    [
        (0.90, 0.90, 0.90, "BernoulliNB"),  # three-way tie -> simplest
        (0.90, 0.95, 0.95, "LogisticRegression"),  # tie for best -> simpler of the two
        (0.90, 0.92, 0.95, "RandomForestClassifier"),  # clear winner
        (0.96, 0.92, 0.95, "BernoulliNB"),
    ],
)
def test_select_model_name_picks_best_and_prefers_simpler_on_ties(
    nb: float, lr: float, rf: float, expected: str
) -> None:
    assert select_model_name(_cv_results(nb, lr, rf)) == expected


# --- training -----------------------------------------------------------------


def test_training_writes_model_and_metrics_files(trained_run: TrainedRun) -> None:
    assert (trained_run.folder / "model.joblib").is_file()
    assert (trained_run.folder / "metrics.json").is_file()


def test_training_artifact_contains_model_vocabulary_and_conditions(
    trained_run: TrainedRun,
) -> None:
    artifact = joblib.load(trained_run.folder / "model.joblib")
    assert set(artifact) == {"model", "symptoms", "conditions", "metadata"}
    assert artifact["symptoms"] == list(SYMPTOMS)
    assert artifact["conditions"] == sorted(CONDITIONS)
    assert list(artifact["model"].classes_) == artifact["conditions"]
    assert artifact["metadata"]["seed"] == 42


def test_trained_model_returns_probabilities_that_sum_to_one(
    trained_run: TrainedRun,
) -> None:
    artifact = joblib.load(trained_run.folder / "model.joblib")
    vector = [[1 if name == "fever" else 0 for name in artifact["symptoms"]]]
    probabilities = artifact["model"].predict_proba(vector)[0]
    assert len(probabilities) == len(CONDITIONS)
    assert probabilities.sum() == pytest.approx(1.0)


def test_training_meets_accuracy_targets(trained_run: TrainedRun) -> None:
    test_metrics = trained_run.metrics["test"]
    assert test_metrics["accuracy"] >= MIN_TOP1_ACCURACY
    assert test_metrics["top3_accuracy"] >= MIN_TOP3_ACCURACY


def test_metrics_include_cv_comparison_and_test_scores(trained_run: TrainedRun) -> None:
    metrics = trained_run.metrics
    assert set(metrics["cv_comparison"]) == CANDIDATE_NAMES
    assert metrics["selected_model"] in CANDIDATE_NAMES
    assert {"accuracy", "top3_accuracy", "macro_f1"} <= set(metrics["test"])
    assert set(metrics["test"]["per_class"]) == set(CONDITIONS)
    assert len(metrics["test"]["confusion_matrix"]["matrix"]) == len(CONDITIONS)
    assert "synthetic" in metrics["note"]


def test_metrics_file_matches_returned_metrics(trained_run: TrainedRun) -> None:
    saved = json.loads((trained_run.folder / "metrics.json").read_text("utf-8"))
    assert saved == trained_run.metrics


def test_training_twice_gives_identical_files(
    trained_run: TrainedRun, tmp_path: Path
) -> None:
    dataset_path = tmp_path / "dataset.csv"
    write_dataset(dataset_path)
    train(dataset_path, tmp_path / "model.joblib", tmp_path / "metrics.json")
    for name in ("model.joblib", "metrics.json"):
        first = (trained_run.folder / name).read_bytes()
        assert (tmp_path / name).read_bytes() == first, name


# --- committed artifacts ------------------------------------------------------


def test_committed_metrics_meet_accuracy_targets() -> None:
    metrics = json.loads(METRICS_PATH.read_text("utf-8"))
    assert metrics["test"]["accuracy"] >= MIN_TOP1_ACCURACY
    assert metrics["test"]["top3_accuracy"] >= MIN_TOP3_ACCURACY


def test_committed_model_matches_vocabulary_and_conditions() -> None:
    artifact = joblib.load(MODEL_PATH)
    assert artifact["symptoms"] == list(SYMPTOMS)
    assert sorted(artifact["conditions"]) == sorted(CONDITIONS)


# --- command-line entry points (python -m ml.generate_dataset / ml.train) -----


def test_generate_dataset_command_writes_the_dataset_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        generate_dataset, "write_dataset", lambda *a, **k: calls.append("written")
    )
    generate_dataset.main()
    assert calls == ["written"]


def test_train_command_trains_once_and_logs_a_summary(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    fake: dict[str, Any] = {
        "cv_comparison": {"BernoulliNB": {"mean_accuracy": 0.9, "std_accuracy": 0.01}},
        "selected_model": "BernoulliNB",
        "test": {"accuracy": 0.8, "top3_accuracy": 0.95, "macro_f1": 0.75},
    }
    runs: list[int] = []
    monkeypatch.setattr(train_module, "train", lambda: runs.append(1) or fake)
    with caplog.at_level(logging.INFO):
        train_module.main()
    assert runs == [1]
    assert "Selected: BernoulliNB" in caplog.text
    assert "Test accuracy 0.8000 | top-3 0.9500 | macro-F1 0.7500" in caplog.text
