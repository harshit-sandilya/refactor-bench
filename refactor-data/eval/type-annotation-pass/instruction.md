# Access-Log Module Type Annotation Pass

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

access_log.py parses web-server access logs and builds summary reports. It was written
without any type hints: no public function or method has parameter or return
annotations, the module has no module-level docstring, most functions and both classes
have no docstring at all, and the few docstrings that exist are badly formed (an
overlong summary line, or a summary that runs straight into a second line with no blank
line). There are also a couple of small lint issues. Bring the module up to the Google
Python Style Guide: annotate every public function and method (parameters and return
types), add a module docstring and Google-style docstrings (one-line summary under 80
characters, blank line, then Args/Returns sections where useful) for every public
function, method and class, keep lines within 80 characters, and leave behaviour
unchanged so the read-only test suite still passes.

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
- access_log.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
