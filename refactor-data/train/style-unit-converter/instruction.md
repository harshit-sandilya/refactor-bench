# Unit Converter Style Enforcement

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A unit-conversion library split over units.py (unit tables) and converter.py (conversion
functions) breaks the Google Python Style Guide. units.py: no module docstring,
constants that are not UPPER_CASE (Kelvin_Offset, rankine_ratio) and CamelCase module
dicts (LengthFactors, MassFactors), an exception class whose name does not end in
"Error", a public function without a docstring, a docstring summary longer than 80
characters, a generator whose multi-line docstring has no blank line after the summary
and says "Returns:" instead of "Yields:", and missing type hints. converter.py: the
local `units` import placed before the standard library imports, `import re, sys` on one
line (sys is unused), importing the OrderedDict class instead of the collections module,
a lower-case constant (default_precision), a camelCase helper (_splitNumber), a
12-branch if-chain in convert_temperature whose cyclomatic complexity exceeds 10, a
nested comprehension, a bare except, a mutable list default, a semicolon joining two
statements, trailing whitespace, three public functions without docstrings and missing
annotations on most public functions. Fix all of them without changing behaviour:
conversion results, error messages and exception base classes (ValueError / LookupError)
are pinned by the read-only tests, which use only the public functions, so constants,
classes and private helpers may be renamed.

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
- units.py and converter.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 25 tool calls.
