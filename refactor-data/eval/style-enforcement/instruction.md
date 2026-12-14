# Google Python Style Guide Enforcement

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A Python data processing module contains multiple violations of the Google Python Style
Guide across all dimensions: naming conventions, docstring coverage, import
organization, type hint annotations, cyclomatic complexity, and formatting rules. The
agent must bring the codebase to near-perfect style compliance (95%+) by fixing
violations in these areas, with particular emphasis on naming, docstrings, and import
organization. The module contains 30+ total violations including missing docstrings on
public functions, incorrect naming conventions, disorganized imports, missing type
annotations, and formatting issues. The agent should fix all violations while
maintaining existing functionality and not breaking any existing tests. Note: one
existing test currently fails because of a logic bug in the module; fixing it is part of
the task.

## What is graded

Your final repository state is compared with the original. The score improves with:

- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.60)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.20)
- the test suite: every test that passes now must still pass (weight 0.15)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.05)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- data_processor.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 25 tool calls.
