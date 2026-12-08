# Task Manager

A simple command-line task tracker written in Python and backed by SQLite.
It uses only the Python standard library.

## Requirements

- Python 3.8 or newer
- [pytest](https://pytest.org) to run the tests

## Usage

```bash
python tasks.py add "Buy milk"         # add a task (priority defaults to medium)
python tasks.py add "Ship it" -p high  # add a task with a priority: low | medium | high
python tasks.py priority 1 low         # change the priority of task 1
python tasks.py list                   # list all tasks
python tasks.py list --pending         # list only tasks that are not done
python tasks.py count                  # print the total number of tasks
python tasks.py count --pending        # print the number of tasks that are not done
python tasks.py count --done           # print the number of tasks that are done
python tasks.py done 1                 # mark task 1 as done
python tasks.py delete 1               # delete task 1
python tasks.py --db other.db list     # use a different database file
```

Example:

```console
$ python tasks.py add "Buy milk"
Added task 1: Buy milk (medium)
$ python tasks.py add "Ship it" -p high
Added task 2: Ship it (high)
$ python tasks.py done 1
Completed task 1
$ python tasks.py list
[x] 1: Buy milk (medium)
[ ] 2: Ship it (high)
```

Tasks are stored in `tasks.db` in the current folder, which is created on
first run. Use `--db` to point at a different file.

## Running the tests

```bash
python -m pytest -v
```

## Project layout

| File            | What it is                                 |
| --------------- | ------------------------------------------ |
| `tasks.py`      | The application: database layer and CLI    |
| `test_tasks.py` | The pytest test suite                      |
| `CLAUDE.md`     | Project notes and coding rules             |
