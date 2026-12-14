# Library Catalogue Lint Cleanup

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

catalog.py manages a library's titles, copies and loans. It fails `ruff check --select
F,E,W,B` with 19 violations: two imports on one line (one of them, json, unused), a
regex with invalid escape sequences in a normal string, a function defined twice
(normalise_title — only the second definition is ever used), a type comparison with ==,
two `not x in y` membership tests and a `not x is None` identity test, an ambiguous
variable named `l`, date.today() evaluated once in a default argument, a getattr call
with a constant attribute name, an unused local variable, a lambda assigned to a name
inside a loop that captures the loop variables, and three overlong lines. A private
helper (_format_isbn13) is never called. Fix every violation and remove the dead helper
without changing behaviour: error messages, due dates, fines, search order and the text
of reminders and stock lines are pinned by the read-only tests. Done means ruff reports
zero violations and all tests pass.

## What is graded

Your final repository state is compared with the original. The score improves with:

- lint violations (`ruff check --select F,E,W,B .`) (weight 0.60)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.25)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- catalog.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
