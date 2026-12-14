# Flight Booking Dead-Code Removal

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A flight seat-booking service (seatmap.py and booking.py) carries dead code from retired
features. seatmap.py imports a module it never uses, keeps a random-seat kiosk helper
and a group seat-hold class that nothing calls (plus the import only that helper needs),
assigns a local variable it never reads while parsing labels, and has a statement after
a raise. booking.py imports json without using it, keeps a retired loyalty-discount
function and a CSV manifest exporter that nobody calls (and the csv/io imports only the
exporter needs), defines a module-level variable nothing reads, computes two locals that
are never used, and has statements after a return and after a continue. Remove all of
it. "Done" means: no unused imports or variables, no unreachable statements, no
unreferenced top-level functions/classes, a clean ruff run, and the public API exercised
by the read-only test suite behaving exactly as before.

## What is graded

Your final repository state is compared with the original. The score improves with:

- dead code: unused imports, functions, variables, unreachable blocks (weight 0.55)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.30)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- seatmap.py and booking.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
