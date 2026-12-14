# Hotel Reservation Guard-Clause Flattening

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

reservations.py validates hotel booking requests, checks room availability, quotes
prices and computes cancellation fees, but its control flow is a pyramid of nested
if/else blocks. validate_request is a staircase of if statements, with each rejection
message stranded in an else branch far below the condition it belongs to (twelve nested
ifs, cyclomatic complexity 14), and quote_total nests room, night-count, loyalty and
promo checks seven levels deep (complexity 11). The deep indentation pushes several
lines past 80 characters (the NIGHTLY_RATE table is also too long). room_is_free walks
the stay night by night and rescans every booking for each night (nested loops,
quadratic). Flatten the control flow with guard clauses / early returns, split
validation and pricing into small helper functions so no function exceeds complexity 10,
replace the night-by-night scan with a single interval-overlap test per booking, and
keep lines within 80 characters. New helpers need Google-style docstrings and full type
annotations. Every rejection reason, error message, price and fee must stay exactly as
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
- reservations.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
