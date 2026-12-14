# Playlist Manager Lint Cleanup (two modules)

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

A playlist manager is split over tracks.py (track records, duration parsing, genre
aliases) and playlist.py (the Playlist class and JSON round-tripping). Together they
fail `ruff check --select F,E,W,B` with 23 violations. tracks.py: an unused import
(sys), a dict literal that repeats the "hiphop" key, a bare except that re-raises
without chaining, an f-string with no placeholders, a comparison to None with ==, a type
comparison with ==, and an overlong line. playlist.py: a star import from tracks (so
every name it uses is flagged as possibly undefined), a mutable list default argument,
two statements joined by a semicolon, trailing whitespace, an unused loop index, a
lambda assigned to a name, an unused exception variable plus a re-raise without
chaining, an f-string with no placeholders, and two overlong lines. tracks.py also has a
statement after a return that can never run and a private helper (_legacy_bpm_bucket)
that nothing calls. Fix every violation in both files and remove the dead code without
changing behaviour (durations, genre resolution, ordering, JSON output and error
messages are pinned by the read-only tests). Done means ruff reports zero violations and
all tests pass.

## What is graded

Your final repository state is compared with the original. The score improves with:

- lint violations (`ruff check --select F,E,W,B .`) (weight 0.60)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.25)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- tracks.py and playlist.py must not be deleted or renamed.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 20 tool calls.
