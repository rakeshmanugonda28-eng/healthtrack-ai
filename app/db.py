"""SQLite storage for saved results.

Uses only the standard-library sqlite3 module. Every query passes its values
through ? placeholders, never through string formatting (Rules.md section 5).
"""

import json
import logging
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import SAVED_RESULTS_LIMIT

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS saved_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    symptoms    TEXT NOT NULL,
    predictions TEXT NOT NULL
)
"""


class StorageError(Exception):
    """The database could not be created, written or read.

    Carries no user text: the route chooses the message. The sqlite3 error that
    caused it is chained (``__cause__``) and logged where it happened.
    """


@contextmanager
def _connection(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    """Open a connection that commits on success, rolls back on error, and closes."""
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            yield conn
    finally:
        # sqlite3's own `with` only ends the transaction; it does not close.
        conn.close()


def init_db(db_path: str | Path) -> None:
    """Create the database folder and the saved_results table if missing.

    Raises:
        StorageError: if the folder or table cannot be created.
    """
    try:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with _connection(db_path) as conn:
            conn.execute(SCHEMA)
    except (OSError, sqlite3.Error) as exc:
        logger.error("Could not initialise the database", exc_info=True)
        raise StorageError("could not initialise the database") from exc


def save_result(
    db_path: str | Path,
    symptoms: Sequence[str],
    predictions: Sequence[Mapping[str, Any]],
) -> int:
    """Store one result as an immutable snapshot and return its id.

    Args:
        db_path: The SQLite file.
        symptoms: Symptom keys that were used.
        predictions: Items shaped like {"condition": str, "confidence": float}.

    Raises:
        StorageError: if the row cannot be written (nothing is stored).
    """
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        with _connection(db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO saved_results (created_at, symptoms, predictions) "
                "VALUES (?, ?, ?)",
                (
                    created_at,
                    json.dumps(list(symptoms)),
                    json.dumps([dict(item) for item in predictions]),
                ),
            )
            row_id = cursor.lastrowid
    except sqlite3.Error as exc:
        # The traceback shows the sqlite3 error, never the values being saved.
        logger.error("Could not save a result", exc_info=True)
        raise StorageError("could not save the result") from exc
    return row_id


def list_results(
    db_path: str | Path, limit: int = SAVED_RESULTS_LIMIT
) -> list[dict[str, Any]]:
    """Return saved results, newest first, as dicts with parsed JSON fields.

    Each dict has id, created_at (UTC, ISO 8601 text), symptoms (list of keys)
    and predictions (list of {"condition", "confidence"} dicts).

    Raises:
        StorageError: if the table cannot be read.
    """
    try:
        with _connection(db_path) as conn:
            # id, not created_at: it never ties, and AUTOINCREMENT only grows.
            rows = conn.execute(
                "SELECT id, created_at, symptoms, predictions "
                "FROM saved_results ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    except sqlite3.Error as exc:
        logger.error("Could not read saved results", exc_info=True)
        raise StorageError("could not read saved results") from exc
    return [
        {
            "id": row_id,
            "created_at": created_at,
            "symptoms": json.loads(symptoms),
            "predictions": json.loads(predictions),
        }
        for row_id, created_at, symptoms, predictions in rows
    ]
