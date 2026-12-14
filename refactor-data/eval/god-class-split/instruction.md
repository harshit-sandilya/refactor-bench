# God Class Split into Collaborators

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

expense_ledger.py contains ExpenseLedger, a ~200-line god class that mixes four
responsibilities: CSV parsing (import_csv), audit rules (validate), JSON persistence
with format migration (save/load) and reporting (monthly_totals, category_report,
top_expenses). Its methods are long and branchy (several above cyclomatic complexity 10)
and use quadratic patterns: nested loops for duplicate detection, linear `in list`
searches inside loops, sorting inside loops and string concatenation inside loops. The
module also carries dead code (unused imports, an unreferenced legacy helper,
unreachable code after a return) and most methods lack docstrings and type annotations.
Split the responsibilities into focused collaborator classes/functions (new modules are
allowed), keep ExpenseLedger in expense_ledger.py as a thin facade with the same public
methods, signatures and attributes (entries, errors, allowed_categories, limits), use
dict/set/Counter-based algorithms instead of quadratic ones, remove the dead code, and
give every public function/method a docstring and full type annotations (Google style,
lines ≤ 80 chars). Done means: no function above cyclomatic complexity 10, no quadratic
loop patterns, no dead code, a clean style report, and the read-only tests still pass
unchanged.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.50)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.20)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.15)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- expense_ledger.py must keep the ExpenseLedger facade.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 30 tool calls.
