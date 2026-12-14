# Survey Statistics Style Enforcement

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A small survey-analysis package (responses.py parses Likert-scale CSV answers,
survey_stats.py computes per-question statistics) ignores the Google Python Style Guide.
survey_stats.py has no module docstring, puts the local import before the stdlib ones,
imports two modules on one line and pulls a class straight out of collections. Helper
functions and a class use camelCase / lowercase names, an exception class does not end
in "Error", a module-level constant is lower-case, several public functions, classes and
methods lack docstrings, two docstrings run their summary straight into the next line,
and one summary line is over 80 characters. Most public functions have no type hints.
There is also a mutable default argument, a bare except, a semicolon-joined statement,
trailing whitespace, a missing blank line between top-level definitions and an overlong
code line. Fix all of it (renaming internal helpers is fine, the tests only use the
snake_case public API) without changing behaviour; the read-only test suite must keep
passing.

## What is graded

Your final repository state is compared with the original. The score improves with:

- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.65)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.20)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- responses.py and survey_stats.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 25 tool calls.
