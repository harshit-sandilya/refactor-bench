# Dependency Resolver Package Cleanup

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

The depsolve package (depsolve/pins.py parses and matches version pins,
depsolve/graph.py orders the requirement graph and picks versions) needs a combined
cleanup. It has 12 ruff findings (F,E,W,B): unused imports (os, sys, collections.deque),
a bare except that re-raises without `from`, comparisons to None and True with ==, a
mutable list default argument in best_match, unused locals (total, seen) and an
ambiguous variable name `l`. It also carries dead code: an unreferenced _caret_range
helper and describe function, and unreachable statements after return. No function,
class or package __init__ has a docstring and no function except pin_to_string has type
annotations. Fix every lint finding, delete the dead code, and add Google-style
docstrings and full type annotations to all public modules, classes and functions (lines
<= 80 chars, no relative imports), keeping every public function's results and exception
types/messages as pinned by the read-only tests.

## What is graded

Your final repository state is compared with the original. The score improves with:

- lint violations (`ruff check --select F,E,W,B .`) (weight 0.35)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.25)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.25)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- The depsolve package modules must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
