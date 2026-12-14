# Parking Garage Dead-Code Removal

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A parking-garage service (fees.py computes stay fees, garage.py allocates spots and
issues tickets) is littered with dead code. fees.py imports calendar and
datetime.timedelta without using them, defines a currency variable nobody reads, assigns
an unused local in fee_for, has a return after a raise, and keeps an ended weekend-
discount promotion that nothing calls; that function is the only caller of a private
_is_weekend helper, so the helper is dead too once the promotion goes. garage.py imports
json without using it, creates a module logger that is never used (the logging import
exists only for it), keeps a discontinued ValetQueue class and an attendant report
function nobody calls, has a statement after a break, assigns an unused local in leave
and does an unused function-level import in lose_ticket. Remove all of it. "Done" means:
no unused imports or variables, no unreachable statements, no unreferenced top-level
functions/classes, a clean ruff run, and the public API exercised by the read-only test
suite behaving exactly as before.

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
- fees.py and garage.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
