# Duplicate Cell Checks in CSV Schema Validator

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

schema_check.py exposes four functions (validate_rows, clean_rows, error_counts,
render_summary) that each carry their own copy-pasted block for checking one CSV cell
against its column spec: locating the column via header.index(), stripping the raw text,
the required/empty rule, type coercion for int/float/bool/date/str, and the
min/max/choices bounds. Every copy pushes its function to cyclomatic complexity 20+, and
the loops use quadratic patterns: header.index() and `x not in list` searches inside
nested row × column loops, a list.index()-keyed sort, and string concatenation in a
loop. The copies also carry lint problems (an unused import, `!= None` comparisons, bare
`except:`, an unused local, an unused loop variable and an over-long line). Extract the
cell check (column lookup, coercion, bound checks) into small shared helpers, build a
column-position dict once, have all four public functions reuse the helpers, build text
with join(), and fix the lint issues. Done means: every function has cyclomatic
complexity ≤ 10, no quadratic loop patterns remain, ruff (F,E,W,B) reports nothing, and
the output of all four public functions is unchanged so the read-only tests stay green.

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
- schema_check.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
