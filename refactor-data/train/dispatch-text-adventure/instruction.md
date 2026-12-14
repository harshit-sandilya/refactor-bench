# Text Adventure Command Dispatch Table

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

adventure.py interprets player input in handle_command, a single ~95-line if/elif chain
over every verb and its aliases (look/l, go and the n/s/e/w/u/d shortcuts, take/get,
drop, inventory/i, open, unlock, light, score, help/?, quit/q) with a cyclomatic
complexity of 42. The look branch walks each container's contents inside a loop over the
containers and builds its text with += string concatenation. handle_command and
build_world also lack type annotations. Replace the chain with a module-level dict
dispatch table mapping each verb and alias to a small handler function (all handlers
sharing one signature), keep the input normalisation, game-over check and direction
shortcuts in handle_command, build the look text from parts joined once instead of
nested loops with string concatenation, and annotate every public function. Done means:
no function above cyclomatic complexity 10, no nested loops or in-loop string
concatenation, identical response strings and Game state changes as pinned by the read-
only tests, and a clean style report (Google-style docstrings, lines <= 80 chars).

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
- adventure.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
