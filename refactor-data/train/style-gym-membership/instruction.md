# Gym Membership Style Enforcement

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

membership.py (gym plans, quotes, freezes and upgrades) violates the Google Python Style
Guide in every dimension the style grader checks. Naming: lower-case module constants
(base_fee, joining_fee), a CamelCase module-level dict (PlanTable), a lower_case class
(member_card), a camelCase method (monthlyFee), a one-letter helper function (q) and an
exception class whose name does not end in "Error". Docstrings: no module docstring, two
classes and five public functions/methods without one, and a multi-line docstring with
no blank line after its summary. Imports: two modules imported on one line, `from enum
import Enum` (import the module, not the class), and an unused os import. Type hints:
most public functions lack argument and return annotations. Other: a bare except, two
mutable list defaults, a semicolon joining statements, trailing whitespace, a top-level
def preceded by only one blank line, and several lines longer than 80 characters. Fix
all of them without changing behaviour; the read-only tests only use the public
functions and attribute names (name, plan, billing, extras, frozen_days), so internal
names can be changed freely. Exceptions must stay ValueError subclasses.

## What is graded

Your final repository state is compared with the original. The score improves with:

- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.60)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.20)
- the test suite: every test that passes now must still pass (weight 0.15)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.05)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- membership.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 25 tool calls.
