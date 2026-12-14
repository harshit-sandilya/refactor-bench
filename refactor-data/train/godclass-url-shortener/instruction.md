# God Class Split in URL Shortener Service

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

shortener.py contains ShortenerService, a single class that does four jobs at once:
URL/alias validation (scheme, host, length, blocked domains, reserved aliases), base62
short-code generation, link storage with JSON export/import including a v1 → v2 format
migration, and click analytics (source attribution, per-day counts, top source, top
links, text report). Links live in a list of dicts, so every lookup is a linear scan;
shorten() alone has cyclomatic complexity 22, code generation nests a while loop and
rebuilds a list of codes on every attempt, stats() does `in list` and list.index()
lookups inside loops, top_links() is a hand-written insertion sort with insert() in
nested loops, import_json() nests loops and report() concatenates strings in a loop. The
module also has dead code: unused imports, an unreferenced legacy checksum helper, an
unused local and an unreachable statement after a return. Split the responsibilities
into focused collaborators (new modules are allowed: e.g. a URL policy, a code
generator, a dict-backed link store with (de)serialisation, and click analytics), keep
ShortenerService in shortener.py as a thin facade with the same constructor, methods,
return values and exceptions, use dict/Counter/sorted-based algorithms instead of
quadratic ones, and remove the dead code. Done means: no function above cyclomatic
complexity 10, no quadratic loop patterns, no dead code, and the read-only tests still
pass.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.60)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.25)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- shortener.py must keep the ShortenerService facade.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 30 tool calls.
