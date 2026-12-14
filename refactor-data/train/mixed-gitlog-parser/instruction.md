# Git Log Parser Package Cleanup

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

The gitlog package (gitlog/parser.py turns `git log --numstat` text into commit dicts,
gitlog/stats.py aggregates author, file-churn and summary statistics) needs a combined
cleanup. ruff (F,E,W,B) reports 13 findings: unused imports (json, os), a bare except in
parse_numstat, comparisons to None and True with ==/!=, an f-string without
placeholders, an ambiguous name `l`, an unused loop index from enumerate, unused locals
(count, unused) and a mutable list default for parse_log's `seen` parameter, which is
never used and should be removed. There is also dead code: an unreferenced
_parse_date_legacy helper (and the datetime import only it needs), an unreferenced
busiest_day function and an unreachable statement after parse_log's return. No module
__init__, function or class has type annotations and most lack docstrings. Fix all lint
findings, delete the dead code, and give every public module and function a Google-style
docstring and full type annotations (lines <= 80 chars, no relative imports), keeping
parse_log, parse_author, parse_numstat, author_stats, churn_by_file, top_files and
summary behaving exactly as the read-only tests pin them.

## What is graded

Your final repository state is compared with the original. The score improves with:

- lint violations (`ruff check --select F,E,W,B .`) (weight 0.35)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.25)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.25)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- The gitlog package modules must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
