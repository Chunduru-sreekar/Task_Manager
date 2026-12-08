---
name: add-feature
description: Add a new feature to the task tracker CLI (tasks.py) following the CLAUDE.md rules, write pytest tests for it in test_tasks.py, then run pytest and fix failures until green. Use when the user asks to add, implement or extend a feature or command of the task tracker.
argument-hint: <feature description>
---

# Add a feature to the task tracker

Feature requested: $ARGUMENTS

If the feature description above is empty or too vague to implement, ask the user what the feature should do before changing anything.

## Step 0: Read first

Read `CLAUDE.md`, `tasks.py` and `test_tasks.py` before writing code. Reuse what already exists instead of duplicating it:

- In `tasks.py`: `get_connection`, `init_db`, `_row_to_task`, `format_task`, `build_parser`, `main`, and the `Task` dataclass.
- In `test_tasks.py`: the `conn` fixture (an in-memory database with `init_db` applied) and the `db_path` fixture (a temp file for CLI tests).

## Step 1: Implement the feature in `tasks.py`

Follow every rule in `CLAUDE.md`:

- **Type hints:** annotate every parameter and return type of each new or changed function, including `-> None`.
- **Parameterized SQL:** pass every value through `?` placeholders and a parameter tuple, for example `conn.execute("UPDATE tasks SET title = ? WHERE id = ?", (title, task_id))`. Never put values into SQL with f-strings, `%`, `.format()` or concatenation.
- **Schema changes:** `CREATE TABLE IF NOT EXISTS` won't add a column to a table that already exists. When a feature adds a column, also add a migration in `init_db`: check `PRAGMA table_info(tasks)` and run `ALTER TABLE` only if the column is missing. Existing `tasks.db` files must keep working. Update `Task` and `_row_to_task` to match.
- **Data functions** take `conn: sqlite3.Connection` as their first argument and call `conn.commit()` after writes. They raise `ValueError` for invalid input and return `bool` or `None` for "not found", matching the existing style.
- **CLI features:**
  - Add a subparser or flag in `build_parser`.
  - Add a branch in `main` that prints to stdout on success, prints errors to stderr, and returns 0 or 1.
- Use only the standard library unless the user agrees to a new dependency.

## Step 2: Add tests to `test_tasks.py`

- Write at least one test for every new or changed function. Cover the success path plus the edge and error cases, such as a missing id, invalid input or an empty result.
- Use the `conn` fixture for database-level tests.
- Test the CLI through `main(["--db", db_path, ...])` with `capsys`, and assert both the output and the exit code.
- Never touch the real `tasks.db`.
- If the feature sends user-supplied text into SQL, add a test that an injection-style string such as `"x'); DROP TABLE tasks;--"` is stored as plain text and the table survives.
- If the schema changed, add a test that `init_db` upgrades a database created with the old schema.
- Type-hint the test functions too, for example `-> None` and `capsys: pytest.CaptureFixture[str]`.
- Place the tests under a `# --- <function name> ---` section header, matching the existing layout.

## Step 3: Run pytest and fix failures

1. Run `python -m pytest -q` from the project root. If pytest is missing, install it with `python -m pip install pytest` and run again.
2. If anything fails, read the traceback and fix the cause. Usually the fix belongs in `tasks.py`. Change a test only when the test itself is wrong, and never delete, skip or weaken a test just to make it pass.
3. Repeat until all tests pass, the old ones and the new ones. If tests are still failing after about 5 attempts, stop and report the remaining failures and what you tried.

## Step 4: Review and report

- Check your changes against the `CLAUDE.md` rules:
  - Every new function is fully type-hinted.
  - No SQL is built from strings.
  - Every new or changed function has tests.
- If you added a CLI command or flag, update the **Commands** section of `CLAUDE.md`.
- Give the user a short summary:
  - What changed in `tasks.py`.
  - Which tests were added.
  - Example usage of the new feature.
  - The final pytest result line, for example `34 passed`.
