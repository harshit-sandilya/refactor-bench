# Loan Eligibility Guard-Clause Flattening

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

eligibility.py decides consumer-loan applications (assess), sizes the maximum offer
(max_loan) and screens batches against a watch-list (screen_batch). assess is an arrow-
shaped pyramid of eleven nested if statements, so every decline reason sits in an else
branch dozens of lines below its condition (cyclomatic complexity 14), and its
employment-history and debt-to-income lines run well past 80 characters. max_loan nests
the term, credit-score, bankruptcy and score-band checks (an if/else ladder inside else
branches) to complexity 11. screen_batch tests every applicant id against the watch-list
*list* inside its loop (linear search per item, quadratic overall). Flatten both
decision functions with guard clauses / early returns, extract small helpers (for
example the profile checks and the score-band lookup) so no function exceeds complexity
10, look watch-listed ids up in a set, and keep lines within 80 characters. New helpers
need Google-style docstrings and full type annotations. Decisions, reasons, loan
amounts, error messages and batch grouping order must stay exactly as pinned by the
read-only test suite.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.55)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.30)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- eligibility.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
