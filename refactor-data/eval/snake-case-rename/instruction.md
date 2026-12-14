# Package-Wide snake_case / CapWords Rename

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

The `shipping` package (parcels.py, rates.py, labels.py) was written in a Java-ish
style: helper functions and methods use camelCase names (for example parseWeight,
billableWeight, multiplierFor, renderText), classes use lower-camel names (parcelSpec,
zoneTable, labelLine), module-level constants are camelCase (baseFee, maxWeightKg,
carrierName ...), and several locals are camelCase too. Rename everything to Google/PEP
8 style: functions, methods and variables in lower_snake_case, classes in CapWords,
module constants in UPPER_SNAKE_CASE. The modules call each other's helpers and classes
(labels uses rates and parcels, rates uses parcels), so every call site, attribute
access and type annotation across the package must be updated consistently. Also fix the
lint problems in the package (unused imports, `== None` / `!= None` comparisons, an
unused local variable). Keep the already snake_case public entry points
(parse_parcel_line, quote_shipment, build_label, manifest_summary) and the `parcel_id` /
`weight` / `dims` attributes unchanged; the read-only tests call them and must stay
green. Done means: no camelCase function, method, class or module-constant names remain,
ruff (F,E,W,B) is clean, docstrings and type annotations are kept, and all tests pass.

## What is graded

Your final repository state is compared with the original. The score improves with:

- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.65)
- lint violations (`ruff check --select F,E,W,B .`) (weight 0.20)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- The shipping package modules must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 25 tool calls.
