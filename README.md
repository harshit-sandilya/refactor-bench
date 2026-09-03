# Refactor Bench

An [OpenEnv](https://github.com/meta-pytorch/OpenEnv)-compatible reinforcement learning environment for training and evaluating coding agents on **real Python refactoring** tasks.

Agents work inside a sandboxed git repo: they inspect code, apply patches, run shells, and submit. Rewards come from deterministic graders (lint, style, complexity, coverage, symbols) — not from an LLM judge.

---

## Why this exists

Most coding RL setups score “did tests pass?” That is necessary but thin for refactoring. This environment adds **dense, multi-dimensional quality signals** so a policy can learn incremental cleanup:

- Reduce lint / style / complexity violations relative to a frozen baseline
- Keep tests green and coverage stable
- Respect structural invariants (e.g. read-only `tests/`)
- Prefer efficient solutions via step-budget decay

It is built for **RL post-training / GRPO-style loops**: typed actions and observations over HTTP/WebSocket, Docker-ready server, scenario configs you can extend without rewriting the core loop.

---

## How it works

```
┌─────────────────────┐         reset / step / state         ┌──────────────────────────┐
│  Training client    │  ◄──── HTTP or WebSocket ──────────► │  FastAPI env server      │
│  (policy / script)  │                                       │  RefactorEnvironment     │
└─────────────────────┘                                       └────────────┬─────────────┘
                                                                           │
                                                              ┌────────────▼─────────────┐
                                                              │  Per-episode sandbox     │
                                                              │  git copy of task repo   │
                                                              │  file + shell + graders  │
                                                              └──────────────────────────┘
```

1. **`reset(task_name)`** — load a scenario YAML, copy its baseline repo into an isolated sandbox, compute baseline grader metrics.
2. **`step(action)`** — apply a typed action (`view_file`, `edit_file`, `run_shell`, `submit`, …), re-grade when needed, return observation + reward.
3. **`state()`** — episode metadata (id, task, diffs, penalties) for logging.

Episode ends on `submit`, max steps, or environment completion logic in the sandbox.

### Reward (high level)

On grade events (notably edits / submit / step budget exhaustion):

```
quality   = Σ (grader_weight × grader_score)     # scenario-defined weights
efficiency = max(0, 1 − (step / max_steps) × decay_rate)
step_score = clamp(0.8 × quality + 0.2 × efficiency − penalties, 0, 1)
```

Each grader scores **improvement vs baseline** in `[0, 1]`. Penalties apply for regressions and invariant breaks (e.g. editing tests).

---

## Tasks

Three progressive scenarios live under `refactoring_environment/tasks/`:

| Task | Difficulty | Max steps | Primary signal | What the agent must do |
|------|------------|-----------|----------------|------------------------|
| `lint-cleanup` | Easy | 15 | Lint (50%) + symbols | Clear planted Ruff violations in `utils.py` without touching tests |
| `style-enforcement` | Medium | 25 | Style (60%) | Bring a module toward Google-style naming, docs, imports, types |
| `module-decompose` | Hard | 30 | Complexity (65%) | Reduce high cyclomatic / nested patterns while keeping tests green |

Every scenario declares graders, weights, efficiency decay, and invariants in `scenario.yaml`.

### Graders

| Grader | Signal |
|--------|--------|
| **Lint** | Weighted Ruff violation reduction |
| **Style** | Naming, docstrings, annotations, complexity proxies |
| **Complexity** | Cyclomatic / structural complexity reduction (Radon + AST) |
| **Coverage** | Test pass rate and coverage guardrails |
| **Symbol** | Dead / unused symbol cleanup via dependency graph |

---

## Action & observation space

**Actions** (`RefactorAction`): `view_file`, `list_directory`, `search_codebase`, `git_diff`, `edit_file`, `edit_files`, `run_shell`, `submit`.

**Observations** (`RefactorObservation`) include:

- Task id, description, step budget
- Codebase viewport (file tree / active file / content window)
- Last shell execution (stdout/stderr capped for the agent)
- Grader scores + feedback
- Git status
- Step reward context

Agent-facing shell output is truncated to 8 KB; grader tool runs keep full structured output so scoring stays correct.

---

## Quick start

Requires Python **3.11+**. From the repo root:

```bash
cd refactoring_environment
pip install -e .
# or: uv sync --frozen
```

### Run the unit / integration suite

```bash
cd refactoring_environment
pytest tests/ -v
# or: uv run pytest tests/ -v
```

CI runs this same suite on every push and pull request to `main`.

### Run the environment server

```bash
cd refactoring_environment
uvicorn refactoring_environment.server.app:app --host 0.0.0.0 --port 8000
# or: uv run server
```

### Client usage

```python
from refactoring_environment import RefactoringEnv, RefactorAction

with RefactoringEnv(base_url="http://localhost:8000").sync() as env:
    result = env.reset()  # cycles tasks; or pass task_name via server API kwargs
    result = env.step(
        RefactorAction(
            action_type="view_file",
            params={"path": "utils.py", "line_start": 1, "line_end": 80},
        )
    )
    print(result.observation.grader.scores)
    print(result.reward)
```

### Docker

```bash
cd refactoring_environment
docker build -t refactor-bench:latest .
docker run --rm -p 8000:8000 refactor-bench:latest
```

---

## Repository layout

```
refactor-bench/
├── README.md                          ← you are here
├── requirements.txt                   ← thin root pin set
├── .github/workflows/ci.yml           ← pytest on push / PR → main
├── docs/                              ← design notes & OpenEnv background
└── refactoring_environment/           ← OpenEnv package (server + tasks + tests)
    ├── client.py                      ← typed WebSocket / HTTP client
    ├── models.py                      ← public model re-exports
    ├── models_internal/               ← Action / Observation / State
    ├── server/app.py                  ← FastAPI entrypoint
    ├── environment/                   ← sandbox, graders, scenario registry
    ├── tasks/                         ← scenario.yaml + baseline repos
    ├── inference.py                   ← optional LLM baseline (not required for CI)
    ├── Dockerfile
    └── tests/                         ← pytest suite (~130+ cases)
```

---

## Continuous integration

Workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml)

| Trigger | Job |
|---------|-----|
| Push to `main` | Install with `uv`, run `pytest tests/` |
| PR targeting `main` | Same |

No LLM keys or inference jobs are required — CI validates the environment, graders, and sandbox with Python tests only.

---

## Design docs

Deeper write-ups (architecture, grader math, OpenEnv notes) live in [`docs/`](docs/):

- [`docs/design.md`](docs/design.md) — environment design plan
- [`docs/grading_system.md`](docs/grading_system.md) — grader contracts and reward composition
- [`docs/openenv_guide.md`](docs/openenv_guide.md) — OpenEnv / RL loop context

---

## License

MIT — see package metadata in `refactoring_environment/pyproject.toml`.
