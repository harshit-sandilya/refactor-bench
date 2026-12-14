# Event Scheduler Type Annotation Pass

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A calendar scheduling package (events.py models events and merges busy intervals,
scheduler.py holds per-person calendars and finds free meeting slots) was written
without type hints: none of the public functions or methods in either module annotate
their parameters or return types. On top of that, events.py has no module docstring and
imports math without using it, merge_busy's docstring runs its summary straight into a
second line, free_slots has a docstring summary (and so a source line) longer than 80
characters, agenda has no docstring, and scheduler.py compares to None with == and uses
an f-string with no placeholders. Add precise annotations to every public function and
method (datetime.date / datetime.datetime, Event, Calendar, list/tuple element types,
Optional returns where None is possible), fix the docstring and lint issues, keep lines
within 80 characters, and leave behaviour unchanged so the read-only test suite still
passes.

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
- events.py and scheduler.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
