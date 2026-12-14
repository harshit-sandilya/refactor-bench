# Single-File Lint Cleanup

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A data-processing utility module ships with 10 lint violations (`ruff check --select
F,E,W,B`): four unused imports (F401), a bare except clause (E722), a mutable default
argument (B006), a comparison to None with == (E711), an unused loop variable (B007), an
unused local variable (F841) and an ambiguous variable name (E741). The agent must
eliminate all violations without altering any observable behaviour or touching the test
suite.

## What is graded

Your final repository state is compared with the original. The score improves with:

- lint violations (`ruff check --select F,E,W,B .`) (weight 0.50)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.30)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.10)
- the test suite: every test that passes now must still pass (weight 0.10)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- utils.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
