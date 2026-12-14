# Markdown Table Renderer Type Annotation Pass

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

cells.py and table.py render lists of row mappings as GitHub-flavoured markdown tables
(cell escaping, truncation, number and flag formatting, column alignment and padding).
Docstrings are in place, but not a single public function or method carries type hints:
all twelve public functions and methods (escape_cell, truncate, format_number,
format_flag, display_width, Column.cell_text, Column.rule, Column.pad, parse_alignments,
infer_columns, render_table, render_pairs) lack both parameter and return annotations.
Add precise annotations to every public function and method (for example str / int /
bool, list[str], Mapping[str, Any] for rows, Sequence[Column] | None for optional column
lists, Callable[[Any], str] | None for formatters), keep lines within 80 characters and
the existing Google-style docstrings intact, and leave behaviour unchanged so the read-
only test suite still passes.

## What is graded

Your final repository state is compared with the original. The score improves with:

- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.85)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- cells.py must not be deleted or renamed.
- table.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
