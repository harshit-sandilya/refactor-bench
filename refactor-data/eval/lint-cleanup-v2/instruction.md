# Telemetry Module Lint Cleanup

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

telemetry.py ingests JSON sensor readings and summarises them. It fails a ruff check
(rule families F, E, W and B) with a mix of bug-prone patterns: a regex written as a
normal string with an invalid escape sequence, a function that is defined twice,
exceptions re-raised inside except blocks without chaining the original error, a type
comparison using ==, f-strings with no placeholders, a datetime computed once in a
default argument, a comparison to True, a closure defined inside a loop that captures
the loop variable, lambdas assigned to names, a comparison to None with ==, and a few
overlong lines. It also still carries a retired helper that nothing calls. Fix every
violation and remove the dead helper without changing observable behaviour (error
messages, exception causes, sort order and output formats are pinned by the read-only
test suite). Done means ruff reports zero violations and all tests pass.

## What is graded

Your final repository state is compared with the original. The score improves with:

- lint violations (`ruff check --select F,E,W,B .`) (weight 0.60)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.22)
- the test suite: every test that passes now must still pass (weight 0.18)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- telemetry.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
