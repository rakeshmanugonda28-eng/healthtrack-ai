"""Tests for app/db.py: saving, listing, SQL-injection safety and failures."""

import ast
import logging
import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from flask import Flask

from app import create_app
from app.db import StorageError, init_db, list_results, save_result

APP_DIR = Path(__file__).resolve().parents[1] / "app"

PREDICTIONS = [
    {"condition": "Influenza", "confidence": 0.62},
    {"condition": "Common Cold", "confidence": 0.3},
    {"condition": "Strep Throat", "confidence": 0.08},
]


@pytest.fixture
def ready_db(db_path: str) -> str:
    """A database with the table created and nothing saved yet."""
    init_db(db_path)
    return db_path


def _table_names(db_path: str) -> list[str]:
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        return [name for (name,) in rows]


# --- init_db ------------------------------------------------------------------


def test_init_db_creates_the_folder_the_file_and_the_table(tmp_path: Path) -> None:
    path = str(tmp_path / "nested" / "folder" / "x.db")
    init_db(path)
    assert "saved_results" in _table_names(path)


def test_init_db_twice_keeps_what_was_saved(ready_db: str) -> None:
    save_result(ready_db, ["fever"], PREDICTIONS)
    init_db(ready_db)
    assert len(list_results(ready_db)) == 1


def test_init_db_failure_raises_storage_error_and_logs_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    not_a_folder = tmp_path / "file.txt"
    not_a_folder.write_text("x")
    with caplog.at_level(logging.ERROR), pytest.raises(StorageError):
        init_db(str(not_a_folder / "x.db"))
    assert any(r.levelno == logging.ERROR and r.exc_info for r in caplog.records)


def test_create_app_stops_when_the_database_cannot_be_created(
    make_app: Callable[..., Flask], tmp_path: Path
) -> None:
    not_a_folder = tmp_path / "file.txt"
    not_a_folder.write_text("x")
    with pytest.raises(StorageError):
        make_app(DATABASE_PATH=str(not_a_folder / "x.db"))


def test_create_app_creates_the_database_it_is_configured_with(
    make_app: Callable[..., Flask], db_path: str
) -> None:
    make_app()
    assert "saved_results" in _table_names(db_path)


def test_tests_use_a_temporary_default_database_not_instance_folder(
    tmp_path: Path,
) -> None:
    app = create_app({"TESTING": True, "SECRET_KEY": "x"})  # no DATABASE_PATH given
    assert Path(app.config["DATABASE_PATH"]).parent == tmp_path
    assert "instance" not in Path(app.config["DATABASE_PATH"]).parts


# --- save and list ------------------------------------------------------------


def test_save_then_list_round_trips_symptoms_and_predictions(ready_db: str) -> None:
    row_id = save_result(ready_db, ["fever", "sore_throat"], PREDICTIONS)
    [entry] = list_results(ready_db)
    assert entry["id"] == row_id
    assert entry["symptoms"] == ["fever", "sore_throat"]
    assert entry["predictions"] == PREDICTIONS


def test_list_returns_the_newest_first(ready_db: str) -> None:
    ids = [save_result(ready_db, [name], PREDICTIONS) for name in ("a", "b", "c")]
    listed = list_results(ready_db)
    assert [e["id"] for e in listed] == ids[::-1]
    assert [e["symptoms"] for e in listed] == [["c"], ["b"], ["a"]]


def test_list_is_empty_before_anything_is_saved(ready_db: str) -> None:
    assert list_results(ready_db) == []


def test_list_respects_the_limit(ready_db: str) -> None:
    for i in range(5):
        save_result(ready_db, [f"s{i}"], PREDICTIONS)
    listed = list_results(ready_db, limit=2)
    assert [e["symptoms"] for e in listed] == [["s4"], ["s3"]]


def test_save_stamps_the_current_utc_time(ready_db: str) -> None:
    before = datetime.now(timezone.utc).replace(microsecond=0)
    save_result(ready_db, ["fever"], PREDICTIONS)
    [entry] = list_results(ready_db)
    stamp = datetime.fromisoformat(entry["created_at"])
    assert stamp.utcoffset() == timedelta(0)
    assert before <= stamp <= datetime.now(timezone.utc)


def test_save_accepts_any_mapping_and_keeps_float_precision(ready_db: str) -> None:
    save_result(ready_db, ["fever"], [{"condition": "A", "confidence": 0.123456789}])
    assert list_results(ready_db)[0]["predictions"][0]["confidence"] == 0.123456789


def test_non_ascii_text_survives_the_round_trip(ready_db: str) -> None:
    save_result(ready_db, ["fièvre", "头痛"], PREDICTIONS)
    assert list_results(ready_db)[0]["symptoms"] == ["fièvre", "头痛"]


# --- SQL injection ------------------------------------------------------------

INJECTIONS = [
    "'); DROP TABLE saved_results;--",
    "Robert'); DELETE FROM saved_results;--",
    "' OR '1'='1",
    '"; DROP TABLE saved_results; --',
    "1; UPDATE saved_results SET symptoms='pwned'",
]


@pytest.mark.parametrize("text", INJECTIONS)
def test_sql_injection_style_symptoms_are_stored_as_plain_text(
    ready_db: str, text: str
) -> None:
    save_result(ready_db, ["fever"], PREDICTIONS)
    save_result(ready_db, [text], PREDICTIONS)
    listed = list_results(ready_db)
    assert [e["symptoms"] for e in listed] == [[text], ["fever"]]
    assert "saved_results" in _table_names(ready_db)


@pytest.mark.parametrize("text", INJECTIONS)
def test_sql_injection_style_prediction_names_are_stored_as_plain_text(
    ready_db: str, text: str
) -> None:
    save_result(ready_db, ["fever"], [{"condition": text, "confidence": 0.5}])
    assert list_results(ready_db)[0]["predictions"][0]["condition"] == text
    assert len(list_results(ready_db)) == 1


def test_the_limit_value_cannot_be_used_to_inject_sql(ready_db: str) -> None:
    save_result(ready_db, ["fever"], PREDICTIONS)
    evil_limit: Any = "1; DROP TABLE saved_results"
    with pytest.raises(StorageError):
        list_results(ready_db, limit=evil_limit)
    assert len(list_results(ready_db)) == 1


def test_sql_is_never_built_with_string_formatting() -> None:
    """Every execute() call gets a literal string or the SCHEMA constant.

    Reading the syntax tree (not the text) catches "..." + x, "..." % x,
    "...".format(x) and f"..." alike: all of them are not plain literals.
    """
    tree = ast.parse((APP_DIR / "db.py").read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "execute"
    ]
    assert len(calls) == 3  # create table, insert, select
    for call in calls:
        first = call.args[0]
        is_literal = isinstance(first, ast.Constant) and isinstance(first.value, str)
        assert is_literal or (isinstance(first, ast.Name) and first.id == "SCHEMA")
    # A call that passes values must pass them as the second argument (the ? list).
    assert sum(len(call.args) == 2 for call in calls) == 2


# --- failures -----------------------------------------------------------------


def test_save_failure_raises_storage_error_and_logs_without_symptoms(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder_not_file = str(tmp_path)  # sqlite cannot open a folder as a database
    with caplog.at_level(logging.INFO), pytest.raises(StorageError):
        save_result(folder_not_file, ["very_private_symptom"], PREDICTIONS)
    assert any(r.levelno == logging.ERROR and r.exc_info for r in caplog.records)
    assert "very_private_symptom" not in caplog.text


def test_save_failure_stores_nothing(ready_db: str) -> None:
    with sqlite3.connect(ready_db) as conn:
        conn.execute("DROP TABLE saved_results")
    with pytest.raises(StorageError):
        save_result(ready_db, ["fever"], PREDICTIONS)
    init_db(ready_db)
    assert list_results(ready_db) == []


def test_list_failure_raises_storage_error(tmp_path: Path) -> None:
    with pytest.raises(StorageError):
        list_results(str(tmp_path))


def test_storage_error_chains_the_original_sqlite_error(tmp_path: Path) -> None:
    with pytest.raises(StorageError) as caught:
        list_results(str(tmp_path))
    assert isinstance(caught.value.__cause__, sqlite3.Error)
