"""Tests for tasks.py."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

import tasks
from tasks import (
    DEFAULT_PRIORITY,
    PRIORITIES,
    Task,
    add_task,
    build_parser,
    complete_task,
    count_tasks,
    delete_task,
    format_task,
    get_connection,
    get_task,
    init_db,
    list_tasks,
    main,
    set_priority,
    validate_priority,
)


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = get_connection(":memory:")
    init_db(connection)
    yield connection
    connection.close()


@pytest.fixture
def db_path(tmp_path: Path) -> str:
    return str(tmp_path / "test.db")


# --- get_connection ---------------------------------------------------------


def test_get_connection_returns_row_factory_connection(db_path: str) -> None:
    c = get_connection(db_path)
    try:
        assert isinstance(c, sqlite3.Connection)
        assert c.row_factory is sqlite3.Row
    finally:
        c.close()


# --- init_db ----------------------------------------------------------------


def test_init_db_creates_tasks_table(conn: sqlite3.Connection) -> None:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = ? AND name = ?",
        ("table", "tasks"),
    ).fetchone()
    assert row is not None


def test_init_db_is_idempotent(conn: sqlite3.Connection) -> None:
    add_task(conn, "keep me")
    init_db(conn)
    assert len(list_tasks(conn)) == 1


def test_init_db_migrates_old_schema_without_priority(db_path: str) -> None:
    old = sqlite3.connect(db_path)
    old.execute(
        "CREATE TABLE tasks ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "title TEXT NOT NULL, "
        "done INTEGER NOT NULL DEFAULT 0, "
        "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    old.execute("INSERT INTO tasks (title) VALUES (?)", ("legacy",))
    old.commit()
    old.close()

    c = get_connection(db_path)
    try:
        init_db(c)
        init_db(c)  # running the migration twice must be safe
        legacy = get_task(c, 1)
        assert legacy is not None
        assert legacy.title == "legacy"
        assert legacy.priority == DEFAULT_PRIORITY
        new_id = add_task(c, "fresh", "high")
        fresh = get_task(c, new_id)
        assert fresh is not None and fresh.priority == "high"
    finally:
        c.close()


# --- validate_priority ------------------------------------------------------


@pytest.mark.parametrize("level", PRIORITIES)
def test_validate_priority_accepts_known_levels(level: str) -> None:
    assert validate_priority(level) == level


def test_validate_priority_normalizes_case_and_whitespace() -> None:
    assert validate_priority("  HIGH ") == "high"


@pytest.mark.parametrize("bad", ["", "urgent", "hi", "x'); DROP TABLE tasks;--"])
def test_validate_priority_rejects_unknown(bad: str) -> None:
    with pytest.raises(ValueError):
        validate_priority(bad)


# --- _row_to_task -----------------------------------------------------------


def test_row_to_task_converts_row(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT INTO tasks (title, done, priority) VALUES (?, ?, ?)",
        ("raw", 1, "low"),
    )
    row = conn.execute(
        "SELECT id, title, done, created_at, priority FROM tasks"
    ).fetchone()
    task = tasks._row_to_task(row)
    assert task.title == "raw"
    assert task.done is True
    assert task.priority == "low"


# --- add_task ---------------------------------------------------------------


def test_add_task_returns_incrementing_ids(conn: sqlite3.Connection) -> None:
    first = add_task(conn, "one")
    second = add_task(conn, "two")
    assert second == first + 1


def test_add_task_strips_title(conn: sqlite3.Connection) -> None:
    task_id = add_task(conn, "  padded  ")
    task = get_task(conn, task_id)
    assert task is not None
    assert task.title == "padded"
    assert task.done is False


def test_add_task_defaults_to_medium_priority(conn: sqlite3.Connection) -> None:
    task = get_task(conn, add_task(conn, "plain"))
    assert task is not None and task.priority == "medium"


def test_add_task_with_priority(conn: sqlite3.Connection) -> None:
    task = get_task(conn, add_task(conn, "urgent thing", "High"))
    assert task is not None and task.priority == "high"


def test_add_task_rejects_invalid_priority(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValueError):
        add_task(conn, "title", "urgent")
    assert list_tasks(conn) == []


@pytest.mark.parametrize("title", ["", "   ", "\t\n"])
def test_add_task_rejects_empty_title(conn: sqlite3.Connection, title: str) -> None:
    with pytest.raises(ValueError):
        add_task(conn, title)


def test_add_task_is_safe_from_sql_injection(conn: sqlite3.Connection) -> None:
    evil = "x'); DROP TABLE tasks;--"
    task_id = add_task(conn, evil)
    task = get_task(conn, task_id)
    assert task is not None
    assert task.title == evil
    assert len(list_tasks(conn)) == 1


# --- list_tasks -------------------------------------------------------------


def test_list_tasks_empty(conn: sqlite3.Connection) -> None:
    assert list_tasks(conn) == []


def test_list_tasks_all_and_pending(conn: sqlite3.Connection) -> None:
    a = add_task(conn, "a")
    b = add_task(conn, "b")
    complete_task(conn, a)

    all_tasks = list_tasks(conn)
    assert [t.id for t in all_tasks] == [a, b]
    assert all(isinstance(t, Task) for t in all_tasks)

    pending = list_tasks(conn, include_done=False)
    assert [t.id for t in pending] == [b]


# --- count_tasks ------------------------------------------------------------


def test_count_tasks_empty(conn: sqlite3.Connection) -> None:
    assert count_tasks(conn) == 0


def test_count_tasks_includes_done_and_pending(conn: sqlite3.Connection) -> None:
    a = add_task(conn, "a")
    add_task(conn, "b")
    add_task(conn, "c")
    complete_task(conn, a)
    assert count_tasks(conn) == 3


def test_count_tasks_pending_only(conn: sqlite3.Connection) -> None:
    a = add_task(conn, "a")
    b = add_task(conn, "b")
    add_task(conn, "c")
    complete_task(conn, a)
    assert count_tasks(conn, include_done=False) == 2
    complete_task(conn, b)
    assert count_tasks(conn, include_done=False) == 1


def test_count_tasks_pending_empty_and_all_done(conn: sqlite3.Connection) -> None:
    assert count_tasks(conn, include_done=False) == 0
    complete_task(conn, add_task(conn, "only"))
    assert count_tasks(conn, include_done=False) == 0
    assert count_tasks(conn) == 1


def test_count_tasks_done_only(conn: sqlite3.Connection) -> None:
    a = add_task(conn, "a")
    b = add_task(conn, "b")
    add_task(conn, "c")
    assert count_tasks(conn, only_done=True) == 0
    complete_task(conn, a)
    assert count_tasks(conn, only_done=True) == 1
    complete_task(conn, b)
    assert count_tasks(conn, only_done=True) == 2
    assert count_tasks(conn) == 3


def test_count_tasks_done_only_empty(conn: sqlite3.Connection) -> None:
    assert count_tasks(conn, only_done=True) == 0


def test_count_tasks_rejects_done_only_with_pending(
    conn: sqlite3.Connection,
) -> None:
    with pytest.raises(ValueError):
        count_tasks(conn, include_done=False, only_done=True)


def test_count_tasks_after_delete(conn: sqlite3.Connection) -> None:
    a = add_task(conn, "a")
    add_task(conn, "b")
    delete_task(conn, a)
    assert count_tasks(conn) == 1


# --- get_task ---------------------------------------------------------------


def test_get_task_found(conn: sqlite3.Connection) -> None:
    task_id = add_task(conn, "find me")
    task = get_task(conn, task_id)
    assert task is not None
    assert task.id == task_id
    assert task.title == "find me"
    assert task.created_at


def test_get_task_missing(conn: sqlite3.Connection) -> None:
    assert get_task(conn, 999) is None


# --- set_priority -----------------------------------------------------------


def test_set_priority_updates_task(conn: sqlite3.Connection) -> None:
    task_id = add_task(conn, "reprioritize")
    assert set_priority(conn, task_id, "low") is True
    task = get_task(conn, task_id)
    assert task is not None and task.priority == "low"


def test_set_priority_missing_returns_false(conn: sqlite3.Connection) -> None:
    assert set_priority(conn, 99, "high") is False


def test_set_priority_rejects_invalid(conn: sqlite3.Connection) -> None:
    task_id = add_task(conn, "keep", "high")
    with pytest.raises(ValueError):
        set_priority(conn, task_id, "x'); DROP TABLE tasks;--")
    task = get_task(conn, task_id)
    assert task is not None and task.priority == "high"


# --- complete_task ----------------------------------------------------------


def test_complete_task_marks_done(conn: sqlite3.Connection) -> None:
    task_id = add_task(conn, "finish")
    assert complete_task(conn, task_id) is True
    task = get_task(conn, task_id)
    assert task is not None and task.done is True


def test_complete_task_missing_returns_false(conn: sqlite3.Connection) -> None:
    assert complete_task(conn, 42) is False


# --- delete_task ------------------------------------------------------------


def test_delete_task_removes_row(conn: sqlite3.Connection) -> None:
    task_id = add_task(conn, "remove")
    assert delete_task(conn, task_id) is True
    assert get_task(conn, task_id) is None


def test_delete_task_missing_returns_false(conn: sqlite3.Connection) -> None:
    assert delete_task(conn, 42) is False


# --- format_task ------------------------------------------------------------


def test_format_task_pending() -> None:
    task = Task(id=3, title="Buy milk", done=False, created_at="2026-01-01")
    assert format_task(task) == "[ ] 3: Buy milk (medium)"


def test_format_task_done_with_priority() -> None:
    task = Task(
        id=3, title="Buy milk", done=True, created_at="2026-01-01", priority="high"
    )
    assert format_task(task) == "[x] 3: Buy milk (high)"


# --- build_parser -----------------------------------------------------------


def test_build_parser_parses_subcommands() -> None:
    parser = build_parser()

    args = parser.parse_args(["add", "hello"])
    assert args.command == "add" and args.title == "hello"
    assert args.db == tasks.DEFAULT_DB_PATH
    assert args.priority == DEFAULT_PRIORITY

    args = parser.parse_args(["add", "hello", "--priority", "high"])
    assert args.priority == "high"
    assert parser.parse_args(["add", "hello", "-p", "low"]).priority == "low"

    args = parser.parse_args(["priority", "4", "low"])
    assert args.command == "priority" and args.id == 4 and args.level == "low"

    args = parser.parse_args(["--db", "x.db", "list", "--pending"])
    assert args.command == "list" and args.pending is True and args.db == "x.db"

    args = parser.parse_args(["count"])
    assert args.command == "count" and args.pending is False and args.done is False
    assert parser.parse_args(["count", "--pending"]).pending is True
    assert parser.parse_args(["count", "--done"]).done is True

    args = parser.parse_args(["done", "5"])
    assert args.command == "done" and args.id == 5

    args = parser.parse_args(["delete", "7"])
    assert args.command == "delete" and args.id == 7


def test_build_parser_requires_command() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_build_parser_rejects_non_int_id() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["done", "abc"])


@pytest.mark.parametrize(
    "argv", [["add", "x", "--priority", "urgent"], ["priority", "1", "urgent"]]
)
def test_build_parser_rejects_invalid_priority(argv: list[str]) -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(argv)


def test_build_parser_count_rejects_pending_and_done_together() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["count", "--pending", "--done"])


def test_build_parser_count_rejects_extra_args() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["count", "extra"])


# --- main -------------------------------------------------------------------


def test_main_add_and_list(db_path: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--db", db_path, "add", "Write tests"]) == 0
    assert "Added task 1: Write tests (medium)" in capsys.readouterr().out

    assert main(["--db", db_path, "list"]) == 0
    assert "[ ] 1: Write tests (medium)" in capsys.readouterr().out


def test_main_add_with_priority(
    db_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--db", db_path, "add", "Ship it", "--priority", "high"]) == 0
    assert "Added task 1: Ship it (high)" in capsys.readouterr().out

    assert main(["--db", db_path, "list"]) == 0
    assert "[ ] 1: Ship it (high)" in capsys.readouterr().out


def test_main_priority_command(
    db_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--db", db_path, "add", "Later"])
    capsys.readouterr()

    assert main(["--db", db_path, "priority", "1", "low"]) == 0
    assert "Set priority of task 1 to low" in capsys.readouterr().out

    main(["--db", db_path, "list"])
    assert "[ ] 1: Later (low)" in capsys.readouterr().out


def test_main_priority_missing(
    db_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--db", db_path, "priority", "99", "high"]) == 1
    assert "not found" in capsys.readouterr().err


def test_main_list_empty(db_path: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--db", db_path, "list"]) == 0
    assert "No tasks." in capsys.readouterr().out


def test_main_count_empty(db_path: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--db", db_path, "count"]) == 0
    assert capsys.readouterr().out.strip() == "0"


def test_main_count(db_path: str, capsys: pytest.CaptureFixture[str]) -> None:
    main(["--db", db_path, "add", "first"])
    main(["--db", db_path, "add", "second"])
    main(["--db", db_path, "done", "1"])
    capsys.readouterr()

    assert main(["--db", db_path, "count"]) == 0
    assert capsys.readouterr().out.strip() == "2"

    assert main(["--db", db_path, "count", "--pending"]) == 0
    assert capsys.readouterr().out.strip() == "1"

    assert main(["--db", db_path, "count", "--done"]) == 0
    assert capsys.readouterr().out.strip() == "1"


def test_main_count_done_empty(
    db_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--db", db_path, "count", "--done"]) == 0
    assert capsys.readouterr().out.strip() == "0"


def test_main_count_pending_empty(
    db_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--db", db_path, "count", "--pending"]) == 0
    assert capsys.readouterr().out.strip() == "0"


def test_main_add_empty_title_fails(
    db_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--db", db_path, "add", "   "]) == 1
    assert "Error" in capsys.readouterr().err


def test_main_done_and_pending_filter(
    db_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--db", db_path, "add", "first"])
    main(["--db", db_path, "add", "second"])
    capsys.readouterr()

    assert main(["--db", db_path, "done", "1"]) == 0
    assert "Completed task 1" in capsys.readouterr().out

    assert main(["--db", db_path, "list", "--pending"]) == 0
    out = capsys.readouterr().out
    assert "first" not in out
    assert "[ ] 2: second" in out


def test_main_done_missing(db_path: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--db", db_path, "done", "99"]) == 1
    assert "not found" in capsys.readouterr().err


def test_main_delete(db_path: str, capsys: pytest.CaptureFixture[str]) -> None:
    main(["--db", db_path, "add", "temp"])
    capsys.readouterr()
    assert main(["--db", db_path, "delete", "1"]) == 0
    assert "Deleted task 1" in capsys.readouterr().out


def test_main_delete_missing(db_path: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--db", db_path, "delete", "99"]) == 1
    assert "not found" in capsys.readouterr().err
