# Duplicate Logic Extraction in Report Exporters

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

report_export.py contains four exporters (export_orders_csv, export_orders_markdown,
customer_totals, product_totals) that each carry a copy-pasted block for validating an
order (required fields, cancelled/void status, quantity/price parsing, region filter,
discount clamping) and computing its amount. Each copy has high cyclomatic complexity,
and the aggregation/rendering loops use quadratic patterns: string concatenation inside
loops, linear `x not in list` searches, and a nested index-scan loop to update parallel
lists. The copies also carry lint problems (unused imports, `== None` comparisons, bare
`except:`, an unused local and an unused loop variable). Extract the shared validation,
amount calculation, money formatting and grouping into small helpers, have all four
exporters reuse them, build output with join() and dict-based grouping, and fix the lint
issues. Done means: every function has low cyclomatic complexity, no quadratic loop
patterns remain, ruff (F,E,W,B) reports nothing, and the output of all four public
functions is byte-for-byte unchanged so the read-only test suite stays green.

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
- report_export.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
