# CLAUDE.md

This file gives guidance to Claude Code when working in this repository.

## Project overview

A simple command-line task tracker written in Python and backed by SQLite.

- `tasks.py`: the application (database layer and CLI). It uses only the standard library (`sqlite3`, `argparse`, `dataclasses`).
- `test_tasks.py`: the pytest test suite.
- `tasks.db`: the default SQLite database. It is created on first run and should not be committed.

## Commands

```bash
python tasks.py add "Buy milk"      # add a task (priority defaults to medium)
python tasks.py add "Ship it" -p high  # add a task with a priority: low | medium | high
python tasks.py priority 1 low      # change the priority of task 1
python tasks.py list                # list all tasks, e.g. "[ ] 1: Buy milk (medium)"
python tasks.py list --pending      # list only tasks that are not done
python tasks.py count               # print the total number of tasks, e.g. "3"
python tasks.py count --pending     # print the number of tasks that are not done
python tasks.py count --done        # print the number of tasks that are done
python tasks.py done 1              # mark task 1 as done
python tasks.py delete 1            # delete task 1
python tasks.py --db other.db list  # use a different database file

python -m pytest -v                 # run the tests
```

## Rules

1. **Always use type hints.** Every function and method must annotate all of its parameters and its return type, including `-> None`. Annotate module-level constants too.
2. **Write pytest tests for every function.** Any new or changed function in `tasks.py` needs matching tests in `test_tasks.py`. Cover the success path and the edge and error cases. Use the in-memory `conn` fixture for database tests and `tmp_path` for CLI tests. Never touch the real `tasks.db`.
3. **Keep SQL queries parameterized.** Pass every value through `?` placeholders and a parameter tuple, for example `conn.execute("... WHERE id = ?", (task_id,))`. Never build SQL with f-strings, `%`, `.format()` or string concatenation.
