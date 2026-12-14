# Password Policy Type Annotation Pass

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

strength.py (character-class counts, repeated-character runs, ascending sequences,
entropy estimate and rating) and policy.py (Violation, PasswordPolicy,
policy_from_config, evaluate) implement a configurable password policy checker. The code
is documented but completely untyped: none of the public functions or methods has
parameter or return annotations (char_classes, longest_run, has_sequence, entropy_bits,
rating, Violation.as_dict, PasswordPolicy.check, PasswordPolicy.is_acceptable,
policy_from_config, evaluate), and the constructors take a long list of unannotated
keyword defaults. Add precise type hints everywhere public: str / int / float / bool
scalars, dict[str, int] for class counts, list[Violation] for check results, str | None
for the optional username, Iterable[str] for class and blocklist inputs, Mapping[str,
Any] for configuration and dict[str, Any] for reports. Keep lines within 80 characters,
keep the docstrings, and leave behaviour unchanged so the read-only test suite still
passes.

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
- policy.py must not be deleted or renamed.
- strength.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 15 tool calls.
