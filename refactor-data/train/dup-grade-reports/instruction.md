# Duplicate Mark Filtering in Grade Reports

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

gradebook.py has four report functions (class_report, honour_roll, at_risk,
subject_averages) that each repeat the same copy-pasted block: skip marks without a
student/subject or with a withdrawn/excused status, normalise and match the term and
class, parse score and weight, range-check them, and accumulate a weighted average in
three parallel lists keyed through `x not in list` and list.index(). class_report and
honour_roll also each carry their own copy of the A–F letter-grade ladder. The copies
give every function cyclomatic complexity 13–18, and the loops are quadratic:
list.index()/`in list` lookups per mark, sorting inside loops and string concatenation
in a loop. They also carry lint problems (unused imports, `== None`, bare `except:`,
`not x in y`, an unused local and an unused loop variable). Extract the mark filter, the
dict-based weighted-average accumulator and the letter-grade mapping into shared
helpers, have all four functions use them, sort once outside loops, build text with
join(), and fix the lint issues. Done means: no function above cyclomatic complexity 10,
no quadratic loop patterns, ruff (F,E,W,B) clean, and identical output from all four
public functions so the read-only tests stay green.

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
- gradebook.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
