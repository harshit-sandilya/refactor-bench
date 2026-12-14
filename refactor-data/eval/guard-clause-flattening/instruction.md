# Order Processing Guard-Clause Flattening

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

orders.py implements order validation, permission checks, shipping pricing and
fulfilment for a web shop, but every function is written as a deeply nested if/else
pyramid (four to seven levels deep), with the error outcome of each check buried in an
else branch far from the condition that triggers it. Two functions exceed a cyclomatic
complexity of 10, the deepest lines run past 80 characters, and process_order finds each
product by scanning the whole catalog inside the per-item loop and keeps a running total
with += (quadratic patterns). Flatten the control flow using guard clauses / early
returns, extract small helper functions where a function still has too many decision
points, look products up via a dict built once, and compute the subtotal without in-loop
accumulation. shipping_cost also lacks a docstring and type annotations; every public
function (including any new helpers) should have a Google-style docstring and full
annotations. Done means: no function above complexity 10, no quadratic patterns, no
lines over 80 characters, and identical results, error messages and inventory side
effects as pinned by the read-only test suite.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.50)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.33)
- the test suite: every test that passes now must still pass (weight 0.17)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- orders.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
