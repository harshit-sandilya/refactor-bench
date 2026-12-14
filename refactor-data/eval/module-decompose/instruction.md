# Complex Module Decomposition and Simplification

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A monolithic data analysis module contains several overly complex functions with high
cyclomatic complexity (average CC 18, max CC 42) and poor Big-O complexity (multiple
O(n²) and O(n³) patterns). The module has grown organically with nested loops, redundant
computations, and convoluted control flow. The agent must decompose this monolithic
module into smaller, focused functions and classes, significantly reducing both
cyclomatic complexity and computational complexity. Key anti-patterns include: nested
loops (3-4 levels deep), sort-in-loop patterns, string concatenation in loops, and
unmemoized recursive functions. The agent should aim to reduce average CC below 8 and
eliminate all O(n²) and higher complexity patterns while maintaining existing
functionality and ensuring all tests remain green. Note: several existing tests
currently fail because of bugs in the module (an early-return path and a missing
method); fixing them is part of the task.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.65)
- the test suite: every test that passes now must still pass (weight 0.20)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.10)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.05)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- analysis_module.py must exist (though it can be decomposed into multiple files).
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 30 tool calls.
