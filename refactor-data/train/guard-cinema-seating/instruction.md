# Cinema Seat Selection Guard-Clause Flattening

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

seating.py parses seat labels, validates a customer's seat selection and prices tickets
for a multiplex box office. Every function is written as a nested if/else staircase:
parse_seat buries its four error messages in else branches, validate_selection nests its
checks six levels deep (cyclomatic complexity 13) and ticket_price chains the child /
student / senior concession rules through else-inside-else blocks (complexity 11). The
indentation pushes the age-rating message line past 80 characters, and so does the
summing line in order_total. validate_selection also checks each label against the
screening's list of taken seats and a list of already chosen seats inside its loop
(linear search per seat, quadratic overall) and sorts the seat numbers only to compare
the ends. Flatten the control flow with guard clauses / early returns, extract helpers
(per-label checks, concession lookup) so no function exceeds complexity 10, use sets for
the taken/chosen lookups, and keep lines within 80 characters. New helpers need Google-
style docstrings and full type annotations. The first problem reported for a selection
(labels are checked in order), every message, price and exception must stay exactly as
pinned by the read-only test suite.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.55)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.30)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- seating.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
