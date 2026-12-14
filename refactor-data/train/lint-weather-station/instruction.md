# Weather Station Lint Cleanup

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

station.py parses pipe-separated weather-station observations and builds per-station day
summaries. It fails `ruff check --select F,E,W,B` with 15 violations: two unused imports
(os, typing.Tuple), a bare except that also re-raises without chaining the original
error, a mutable list used as a default argument, an unused loop index, a comparison to
None with !=, a comparison to True with ==, a lambda assigned to a module-level name, an
unused local variable, an if-statement and its body on one line, an f-string with no
placeholders, two overlong lines and a line with trailing whitespace. It also carries a
retired private helper (_legacy_kelvin) that nothing calls. Fix every violation and
delete the dead helper without changing observable behaviour: return values, error
messages and report formatting are pinned by the read-only tests. Done means ruff
reports zero violations and all tests pass.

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
- station.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
