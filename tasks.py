"""A simple SQLite-backed task tracker CLI."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from dataclasses import dataclass

DEFAULT_DB_PATH: str = "tasks.db"
PRIORITIES: tuple[str, ...] = ("low", "medium", "high")
DEFAULT_PRIORITY: str = "medium"


@dataclass
class Task:
    id: int
    title: str
    done: bool
    created_at: str
    priority: str = DEFAULT_PRIORITY


def validate_priority(priority: str) -> str:
    """Normalize a priority string and raise ValueError if it is not allowed."""
    value = priority.strip().lower()
    if value not in PRIORITIES:
        raise ValueError(
            f"Invalid priority {priority!r}; choose one of: {', '.join(PRIORITIES)}"
        )
    return value


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection that returns rows addressable by column name."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create the tasks table if it does not exist."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            priority TEXT NOT NULL DEFAULT 'medium'
        )
        """
    )
    # Migration: databases created before the priority feature lack the column.
    columns = {row[1] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()}
    if "priority" not in columns:
        conn.execute(
            "ALTER TABLE tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'medium'"
        )
    conn.commit()


def _row_to_task(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"],
        title=row["title"],
        done=bool(row["done"]),
        created_at=row["created_at"],
        priority=row["priority"],
    )


def add_task(
    conn: sqlite3.Connection, title: str, priority: str = DEFAULT_PRIORITY
) -> int:
    """Insert a new task and return its id.

    Raises ValueError for an empty title or an unknown priority.
    """
    clean = title.strip()
    if not clean:
        raise ValueError("Task title cannot be empty")
    level = validate_priority(priority)
    cur = conn.execute(
        "INSERT INTO tasks (title, priority) VALUES (?, ?)", (clean, level)
    )
    conn.commit()
    if cur.lastrowid is None:  # pragma: no cover - sqlite always sets it on INSERT
        raise RuntimeError("Insert did not return a row id")
    return cur.lastrowid


def list_tasks(conn: sqlite3.Connection, include_done: bool = True) -> list[Task]:
    """Return tasks ordered by id, optionally excluding completed ones."""
    if include_done:
        rows = conn.execute(
            "SELECT id, title, done, created_at, priority FROM tasks ORDER BY id"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, title, done, created_at, priority FROM tasks "
            "WHERE done = ? ORDER BY id",
            (0,),
        ).fetchall()
    return [_row_to_task(row) for row in rows]


def count_tasks(
    conn: sqlite3.Connection, include_done: bool = True, only_done: bool = False
) -> int:
    """Return the number of tasks.

    By default all tasks are counted. ``include_done=False`` counts only pending
    tasks; ``only_done=True`` counts only completed ones. Raises ValueError if
    both are requested, since no task can be pending and done at once.
    """
    if only_done and not include_done:
        raise ValueError("Cannot count only done tasks while excluding done tasks")
    if only_done:
        row = conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE done = ?", (1,)
        ).fetchone()
    elif include_done:
        row = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()
    else:
        row = conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE done = ?", (0,)
        ).fetchone()
    return int(row[0])


def get_task(conn: sqlite3.Connection, task_id: int) -> Task | None:
    """Return the task with the given id, or None if it does not exist."""
    row = conn.execute(
        "SELECT id, title, done, created_at, priority FROM tasks WHERE id = ?",
        (task_id,),
    ).fetchone()
    return _row_to_task(row) if row is not None else None


def set_priority(conn: sqlite3.Connection, task_id: int, priority: str) -> bool:
    """Change a task's priority. Return True if a task was updated.

    Raises ValueError for an unknown priority.
    """
    level = validate_priority(priority)
    cur = conn.execute(
        "UPDATE tasks SET priority = ? WHERE id = ?", (level, task_id)
    )
    conn.commit()
    return cur.rowcount > 0


def complete_task(conn: sqlite3.Connection, task_id: int) -> bool:
    """Mark a task as done. Return True if a task was updated."""
    cur = conn.execute("UPDATE tasks SET done = ? WHERE id = ?", (1, task_id))
    conn.commit()
    return cur.rowcount > 0


def delete_task(conn: sqlite3.Connection, task_id: int) -> bool:
    """Delete a task. Return True if a task was deleted."""
    cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    return cur.rowcount > 0


def format_task(task: Task) -> str:
    """Render a task as a single line, e.g. '[x] 3: Buy milk (high)'."""
    mark = "x" if task.done else " "
    return f"[{mark}] {task.id}: {task.title} ({task.priority})"


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(prog="tasks", description="Simple task tracker")
    parser.add_argument(
        "--db", default=DEFAULT_DB_PATH, help="Path to the SQLite database file"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add_p = sub.add_parser("add", help="Add a new task")
    add_p.add_argument("title", help="Task title")
    add_p.add_argument(
        "--priority",
        "-p",
        choices=PRIORITIES,
        default=DEFAULT_PRIORITY,
        help="Task priority (default: medium)",
    )

    list_p = sub.add_parser("list", help="List tasks")
    list_p.add_argument(
        "--pending", action="store_true", help="Show only tasks that are not done"
    )

    count_p = sub.add_parser("count", help="Print the total number of tasks")
    count_filter = count_p.add_mutually_exclusive_group()
    count_filter.add_argument(
        "--pending", action="store_true", help="Count only tasks that are not done"
    )
    count_filter.add_argument(
        "--done", action="store_true", help="Count only tasks that are done"
    )

    done_p = sub.add_parser("done", help="Mark a task as done")
    done_p.add_argument("id", type=int, help="Task id")

    del_p = sub.add_parser("delete", help="Delete a task")
    del_p.add_argument("id", type=int, help="Task id")

    prio_p = sub.add_parser("priority", help="Change a task's priority")
    prio_p.add_argument("id", type=int, help="Task id")
    prio_p.add_argument("level", choices=PRIORITIES, help="New priority")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI. Return 0 on success, 1 on error."""
    args = build_parser().parse_args(argv)
    conn = get_connection(args.db)
    try:
        init_db(conn)
        if args.command == "add":
            try:
                task_id = add_task(conn, args.title, args.priority)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            print(f"Added task {task_id}: {args.title.strip()} ({args.priority})")
        elif args.command == "list":
            tasks = list_tasks(conn, include_done=not args.pending)
            if not tasks:
                print("No tasks.")
            for task in tasks:
                print(format_task(task))
        elif args.command == "count":
            print(
                count_tasks(conn, include_done=not args.pending, only_done=args.done)
            )
        elif args.command == "done":
            if not complete_task(conn, args.id):
                print(f"Error: task {args.id} not found", file=sys.stderr)
                return 1
            print(f"Completed task {args.id}")
        elif args.command == "delete":
            if not delete_task(conn, args.id):
                print(f"Error: task {args.id} not found", file=sys.stderr)
                return 1
            print(f"Deleted task {args.id}")
        elif args.command == "priority":
            if not set_priority(conn, args.id, args.level):
                print(f"Error: task {args.id} not found", file=sys.stderr)
                return 1
            print(f"Set priority of task {args.id} to {args.level}")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
