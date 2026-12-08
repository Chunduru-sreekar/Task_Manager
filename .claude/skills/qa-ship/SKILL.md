---
name: qa-ship
description: Pre-ship checklist for the task tracker. Runs pytest and stops on failure, cleans up type hints and messy code in tasks.py and test_tasks.py, updates CLAUDE.md for new CLI commands, then summarizes the changes and asks before running git status. Only run when the user types /qa-ship.
disable-model-invocation: true
---

# Ship the task tracker

Run these four steps in order. Do not skip ahead, and do not start a step until the one before it is done.

## Step 1: Run the tests (gate)

Run `python -m pytest -q` from the project root.

- If any test fails or errors, **stop here**. Show the user the failing tests and the end of the pytest output, and do not go on to Step 2. Do not edit code or tests to make them pass as part of this skill; the user decides what to do next.
- If pytest is not installed, say so and stop.
- Only when every test passes, record the result line (for example `64 passed`) and continue.

## Step 2: Clean up `tasks.py` and `test_tasks.py`

Read both files in full and fix:

- **Missing type hints.** Every function and method, including tests, fixtures and private helpers such as `_row_to_task`, must annotate every parameter and its return type, including `-> None`. Module-level constants must be annotated too. Test functions use `-> None`, and `capsys` is typed `pytest.CaptureFixture[str]`.
- **Messy code.** Unused imports or variables, duplicated logic that an existing helper already covers, dead code, inconsistent naming, misleading docstrings or comments, and test sections missing their `# --- <function name> ---` header.
- **CLAUDE.md rule breaks.** Any SQL built with f-strings, `%`, `.format()` or concatenation must be changed to `?` placeholders with a parameter tuple. Any function in `tasks.py` without tests needs tests in `test_tasks.py`.

Rules for this step:

- Keep behavior the same. Clean up only; do not add features, and do not change CLI output or exit codes.
- Never delete, skip or weaken a test.
- If nothing needs fixing, say so and change nothing.
- After any edit, run `python -m pytest -q` again. If anything fails, fix the cleanup until it passes. If tests still fail after about 3 attempts, stop and report what is failing.

## Step 3: Update `CLAUDE.md` for new CLI commands

Compare the subcommands and flags defined in `build_parser()` in `tasks.py` with the **Commands** section of `CLAUDE.md`.

- For each command or flag that the code has but `CLAUDE.md` does not mention, add a line in the same style: `python tasks.py <command> [flags]` followed by a short `# comment` aligned with the others.
- Remove lines for commands that no longer exist.
- If the Commands section already matches the code, change nothing and say so.

## Step 4: Summarize and ask before running git status

Show the user a short summary:

- The pytest result from Step 1, and the final result if Step 2 changed code.
- What was cleaned up in `tasks.py` and `test_tasks.py`, grouped by file, or "no changes".
- What changed in `CLAUDE.md`, or "no changes".

Then ask the user whether to run `git status`, using AskUserQuestion with the options "Run git status" and "Stop here". **Do not run `git status` or any other git command until the user confirms.**

- If they confirm, run `git status` and show the output. If the folder is not a git repository, say so; do not run `git init` unless they ask for it.
- If they decline, stop.

Do not commit, push or open a pull request in this skill.
