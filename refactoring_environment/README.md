# refactoring_environment

A thin [OpenEnv](https://github.com/meta-pytorch/OpenEnv) layer over the Refactor Bench
tasks in [`../refactor-data`](../refactor-data) (Harbor task folders), plus the grader
those tasks' Harbor verifiers run. One grader, two ways to run a task:

| | runs the agent | grades with |
|---|---|---|
| Harbor (`harbor run -p refactor-data/...`) | any harness (e.g. pi) in the task's container | `harbor_grade.py` → `grading.TaskGrader` |
| OpenEnv (`RefactorEnvironment`) | your code, through pi-style tools | `grading.TaskGrader` |

```python
from refactoring_environment import RefactorEnvironment, RefactorAction as A

env = RefactorEnvironment()
obs = env.reset(task_name="lint-cleanup")         # obs.prompt = instruction.md, obs.tools = schemas
obs = env.step(A(tool="read", args={"path": "utils.py"}))
obs = env.step(A(tool="edit", args={"path": "utils.py",
                                    "edits": [{"oldText": "import os\n", "newText": ""}]}))
obs = env.step(A(tool="bash", args={"command": "refactor-check && git diff --stat baseline"}))
obs = env.step(A(tool="submit"))                  # obs.done, obs.reward, obs.grade
```

## Episode

* `reset(task_name=…)` or `reset(split="train"|"eval", seed=…)` copies the task repo into
  a fresh **git working copy**, with the untouched code committed and tagged `baseline`.
  That is exactly the state of `/app` in the Harbor image. The agent can use git to keep
  track of its work and undo it (`git diff baseline`, `git checkout baseline -- f`).
* Tools ([`tools.py`](tools.py)): `read`, `write`, `edit`, `bash` copy pi's built-ins
  (pi-coding-agent 1.5.2: same argument names, limits and messages), so a model sees the
  same interface here as under pi in Harbor. Two more:
  * `check` runs refactor-check;
  * `submit` grades the workspace.
* `refactor-check` ([`check.py`](check.py), also `/usr/local/bin/refactor-check` in every
  task image) reports whether every file compiles, the tests passing vs. the untouched repo,
  and the ruff F/E/W/B violations. It never reports the score.
* The episode ends on `submit` or after `max_steps` tool calls (`scenario.yaml`). The
  reward is given only then.

## Reward ([`grading.py`](grading.py))

```
broken  = a .py file does not compile, OR the suite cannot run, OR fewer tests pass than in
          the untouched repo, OR an invariant fails (e.g. tests/ edited)
Q       = Σ weight_g · score_g        graders/: lint, symbol (dead code), style, complexity, coverage;
                                      each signed in [−1, 1], proportional to problems removed/added
reward  = −1 if broken, else clip((Q − Q_noop) / (Q_oracle − Q_noop), −1, 1)
```

* `Q_noop` is measured on the untouched repo, so doing nothing scores 0.
* `Q_oracle` comes from `tests/reference.json`, so the reference solution scores 1.
* Changes are found by comparing files with the untouched repo, never via git, so
  rewriting git history cannot hide an edit to `tests/`.
* The grading toolchain is pinned to the task images' versions: Python 3.11, ruff 0.15.8,
  radon 6.0.1, pytest 9.0.2.

## Layout

```
environment.py   RefactorEnvironment (OpenEnv reset/step/state)
models.py        RefactorAction(tool, args), RefactorObservation, RefactorState
tools.py         pi-style tools + OpenAI-style schemas
check.py         refactor-check (standard library only)
grading.py       TaskGrader / GradeReport: the reward
harbor_grade.py  Harbor verifier entry point (tests/test.sh)
workspace.py     working copies: copy, git baseline, sandboxed commands, file comparison
graders/         per-grader metrics (lint, symbol, style, complexity, coverage)
tasks/           task registry over refactor-data/, scenario.yaml, invariants
server/, client.py   HTTP/WebSocket server and client (OpenEnv)
```

`refactor-data/build.py` copies `grading.py`, `workspace.py`, `check.py`, `graders/`,
`tasks/` and `harbor_grade.py` into every task's `tests/_grader/`, so Harbor grades with
this exact code.

## Tests

```bash
uv run pytest -m "not slow"     # tools, environment, grading contract, graders
uv run pytest                   # + doing nothing = 0 and reference ≥ 0.9 on all 35 tasks
```
