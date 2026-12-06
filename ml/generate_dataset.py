"""Generate the synthetic symptom dataset (seeded, so every run is identical).

Run with: python -m ml.generate_dataset
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from ml.profiles import CONDITIONS, SYMPTOMS, symptom_probabilities

logger = logging.getLogger(__name__)

SEED = 42
ROWS_PER_CONDITION = 200
TARGET_COLUMN = "condition"
DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "symptom_dataset.csv"


def _sample(
    probabilities: np.ndarray, n_rows: int, rng: np.random.Generator
) -> np.ndarray:
    """Draw n_rows of 0/1 symptom flags; each column is one Bernoulli trial."""
    return (rng.random((n_rows, len(probabilities))) < probabilities).astype(int)


def sample_condition_rows(
    probabilities: list[float], n_rows: int, rng: np.random.Generator
) -> np.ndarray:
    """Sample symptom rows for one condition, re-drawing any all-zero row.

    A patient with no symptoms cannot be classified, so such rows are re-sampled
    instead of dropped; that keeps exactly n_rows per condition.
    """
    probs = np.asarray(probabilities)
    rows = _sample(probs, n_rows, rng)
    empty = ~rows.any(axis=1)
    while empty.any():
        rows[empty] = _sample(probs, int(empty.sum()), rng)
        empty = ~rows.any(axis=1)
    return rows


def build_dataset(
    seed: int = SEED, rows_per_condition: int = ROWS_PER_CONDITION
) -> pd.DataFrame:
    """Build the wide binary dataset: one 0/1 column per symptom plus `condition`."""
    rng = np.random.default_rng(seed)
    frames = []
    for condition in CONDITIONS:
        rows = sample_condition_rows(
            symptom_probabilities(condition), rows_per_condition, rng
        )
        frame = pd.DataFrame(rows, columns=list(SYMPTOMS))
        frame[TARGET_COLUMN] = condition
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def write_dataset(path: Path = DATASET_PATH) -> pd.DataFrame:
    """Generate the dataset and write it to `path` as CSV; return it."""
    dataset = build_dataset()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Explicit "\n" so the file is byte-identical on Windows and Linux.
    dataset.to_csv(path, index=False, lineterminator="\n")
    logger.info("Wrote %d rows to %s", len(dataset), path)
    return dataset


def main() -> None:
    """Command-line entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    write_dataset()


if __name__ == "__main__":
    main()
