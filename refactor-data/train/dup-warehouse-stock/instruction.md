# Duplicate Movement Rules in Warehouse Stock Modules

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

levels.py (on_hand, reorder_list) and reports.py (movement_report, daily_net) each carry
a full copy of the same movement-journal rules: skip voided movements, de-duplicate
movement ids through a `seen` list, match the warehouse case-insensitively, parse the
quantity, and turn the movement kind (receipt, transfer_in, issue, transfer_out, adjust)
into a signed stock delta. Four copies push every function to cyclomatic complexity
16–20, and the loops are quadratic: `id in seen` list searches, list.index() lookups
into parallel lists, sorting inside a loop and string concatenation in a loop. The
modules also carry lint problems (unused imports, `== True`/`== None`, bare `except:`, a
mutable default argument, an f-string without placeholders, an unused local, an unused
loop variable and an over-long line). Move the shared movement rules into one helper
module (for example a generator yielding the applied movements with their delta), have
all four public functions use it with dict/set based bookkeeping, sort once outside
loops, build text with join(), and fix the lint issues. Done means: no function above
cyclomatic complexity 10, no quadratic loop patterns, ruff (F,E,W,B) clean, and
identical results from all four public functions so the read-only tests stay green.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.60)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.25)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- levels.py and reports.py must keep their public functions.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 25 tool calls.
