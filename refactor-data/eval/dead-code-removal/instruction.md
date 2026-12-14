# Billing Package Dead-Code Removal

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A small billing service (pricing.py and invoices.py) has accumulated dead code over
several releases. Both modules contain imports that are never used, local variables that
are assigned but never read, statements that can never execute because they follow a
return, raise or continue, and several top-level helper functions and classes left over
from retired features that nothing in the codebase (or the test suite) calls anymore.
Remove all of it, including any imports that only the removed code needed. "Done" means:
no unused imports or variables, no unreachable statements, no unreferenced top-level
functions/classes, a clean ruff run, and the public API exercised by the read-only test
suite behaving exactly as before.

## What is graded

Your final repository state is compared with the original. The score improves with:

- dead code: unused imports, functions, variables, unreachable blocks (weight 0.55)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.27)
- the test suite: every test that passes now must still pass (weight 0.18)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- pricing.py and invoices.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
