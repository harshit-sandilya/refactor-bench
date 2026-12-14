# Payroll Calculation Function Extraction

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

payroll.py computes payslips in a single 120-line function, compute_payslip, with a
cyclomatic complexity of 31. It validates its inputs, books every timesheet entry (work,
holiday, sick) by scanning all entries inside a loop over the weekdays, splits hours
into regular and overtime (daily limit, weekend premium, 40-hour weekly cap), computes
salaried pay with unpaid leave, pension/union/allowance deductions, progressive income
tax over annualised bands, capped social and medicare contributions and a garnishment,
all inline. The function has no type annotations and some lines exceed 80 characters.
Extract each step into small, well-named helper functions (a dataclass or similar for
the hour totals is welcome) so that no function exceeds cyclomatic complexity 10 and no
function contains nested loops, keep compute_payslip's signature, results (to the cent),
error types and messages identical, annotate compute_payslip and any new public function
with type hints and a Google-style docstring, and keep lines <= 80 characters. Do not
change the arithmetic or the order of floating-point operations.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.65)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.20)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- payroll.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
