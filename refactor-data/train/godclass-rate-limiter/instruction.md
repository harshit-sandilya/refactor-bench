# Rate Limiter God Class Split

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

rate_limiter.py holds RateLimiter, a god class that parses its own configuration (both
dicts and "tier.free=1/3; cost./search=2; block=a,b" spec strings), stores every
client's token bucket as a loose dict, enforces strikes/auto-blocking, keeps global and
per-endpoint metrics and renders a text report. load_config has a cyclomatic complexity
of 20 and allow of 12; report walks every client inside a loop over every tier and sorts
inside that loop. The module also carries dead code (an unused import, an unreferenced
legacy helper, an unused local in report) and no method has a docstring or type
annotations. Split the responsibilities into focused collaborators (e.g. a config parser
module, a TokenBucket / client-state module and a metrics/report module; new modules are
allowed), keep RateLimiter in rate_limiter.py as a thin facade with the same
constructor, public methods, return values, error types and the tiers attribute, remove
the dead code, and give every public class, function and method a Google-style docstring
and full type annotations (lines <= 80 chars). Done means: no function above cyclomatic
complexity 10, no nested loops or sorting inside loops, no dead code, a clean style
report, and the read-only tests still pass unchanged.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.50)
- style findings: naming, docstrings, type hints, import grouping, line length (weight 0.25)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.10)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- rate_limiter.py must keep the RateLimiter facade.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 30 tool calls.
