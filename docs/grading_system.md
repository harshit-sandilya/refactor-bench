# Grading system

Code:

- `refactoring_environment/graders/` holds the per-grader metrics.
- `refactoring_environment/grading.py` (`TaskGrader`) assembles the reward.

One function grades everything:

- OpenEnv episodes;
- Harbor verifiers (`harbor_grade.py`, copied into each task's `tests/_grader/`);
- `refactor-data/validate.py`.

The toolchain is pinned to the task images' versions: Python 3.11, ruff 0.15.8, radon 6.0.1, pytest 9.0.2.

## Graders

Every grader measures the untouched repository once (the **baseline**), then the
final tree. Its score in [−1, 1] is signed and proportional:

```
improved (c ≤ b):  score = (b − c) / b               share of the baseline's problems removed
                           0 if b = 0                nothing to fix: no free points
regressed (c > b): score = −(c − b) / max(b, 5)      proportional; one slip on a clean grader costs 1/5
```

`b` and `c` are the baseline's and the final tree's problem count or cost.

| id           | measures                                                                                                                                                                                                                                                                           | tool                          |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------- |
| `lint`       | Ruff violations, rule families F, E, W, B (a ruff crash scores 0, not "clean")                                                                                                                                                                                                     | `ruff check --select F,E,W,B` |
| `style`      | Google-style rules: naming (N), docstrings (D), import grouping/module imports (I), type hints (T), line length / complexity (C), formatting (F). Compliance is weighted by sub-dimension; signed against the gap to fully compliant, with at least 0.2 of headroom on regressions | AST + regex                   |
| `symbol`     | dead code: unused imports, unused locals, unreferenced functions/classes, unreachable statements                                                                                                                                                                                   | AST + cross-file references   |
| `complexity` | 0.55 · cyclomatic complexity cost Σ(CC − 10)² + 0.45 · Big-O pattern cost (nested loops, linear search or sort inside a loop), each signed                                                                                                                                         | radon + AST                   |
| `coverage`   | constraint: the test pass rate × a coverage multiplier. The multiplier is 1 within 2 points of the baseline's line coverage, then −5% per point lost, down to ½                                                                                                                    | pytest + coverage             |

A task enables a subset of graders with weights in `tests/scenario.yaml`:

```yaml
graders:
  lint: { weight: 0.60 }
  symbol: { weight: 0.25 }
  coverage: { weight: 0.15 }
invariants:
  - type: no_edit
    paths: ["tests/"]
    message: "The test suite is read-only — fix the source, not the tests."
  - type: file_exists
    paths: ["station.py"]
max_steps: 15
```

## Reward

```
Q        = Σ weight_g · score_g
broken   = any .py file fails to compile, OR the test suite cannot run,
           OR fewer tests pass than in the untouched repo, OR an invariant breaks (e.g. tests/ edited)
reward   = −1                                              if broken
         = clip((Q − Q_noop) / (Q_oracle − Q_noop), −1, 1)  otherwise
```

- **Zero point.** `Q_noop` is the quality of the untouched repo, measured when the
  grader is built, so submitting without changes scores exactly 0.
- **Scale.** `Q_oracle` is the quality of `solution/files`, stored in each task's
  `tests/reference.json` by `refactor-data/validate.py --write-refs`. The reference
  solution scores 1.
- **Behaviour.** Static graders skip files they cannot parse, so without the broken
  check a syntax error would look like perfectly clean code (we observed exactly this
  reward hack). Any behaviour break scores −1, below every behaviour-preserving outcome.
- **No cliffs.** Every grader is signed and proportional, so a change that removes
  more problems than it adds scores above 0. An earlier version subtracted a flat
  0.25 whenever any grader got worse. That pushed about half of the reference solution's
  individually correct steps on `dead-code-removal` and `type-annotation-pass` below
  doing nothing (`scripts/reward_granularity.py`).
- **Edits are found by comparing files** with the untouched repo, not via git, so an
  agent rewriting git history cannot hide an edit to `tests/`.
- **No step or efficiency term.** The turn budget bounds episode length.

## What the agent sees

The agent never sees grader scores. `refactor-check`, available in bash in every task
image and as the `check` tool in OpenEnv, reports:

- whether every file compiles;
- `TESTS: n/m pass (before your changes: k/m)`;
- ruff F/E/W/B violations.

The reward is used only for learning and evaluation. _Solved_ = score ≥ 0.8.

## Known quirks

`refactor-data/GRADER_NOTES.md` lists the remaining grader behaviours and which ones
were fixed.
