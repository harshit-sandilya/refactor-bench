"""
Task discovery. Tasks are Harbor tasks living outside this package, in
refactor-data/{train,eval}/<slug>/ (see refactor-data/README.md). OpenEnv is
only a layer on top: it reads a task's code, grader config and reference
solution from that folder and copies the code into a fresh sandbox per episode.

A folder is a task if it has the Harbor layout plus our grader config:

    <slug>/
      instruction.md, task.toml          Harbor
      environment/Dockerfile             Harbor (container for harnessed agents)
      environment/repo/                  the code under refactoring   ← source
      solution/files/                    reference refactor           ← source
      tests/scenario.yaml                graders, invariants, budget  ← source
      tests/test.sh                      Harbor verifier → reward.json
"""

import os
from pathlib import Path

TASK_REPO = Path("environment/repo")
TASK_SOLUTION = Path("solution/files")
TASK_SCENARIO = Path("tests/scenario.yaml")
TASK_REFERENCE = Path("tests/reference.json")

# refactoring_environment/tasks/loader.py → <repo root>
_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TASK_ROOTS = (
    _REPO_ROOT / "refactor-data" / "train",
    _REPO_ROOT / "refactor-data" / "eval",
)

# os.pathsep-separated task roots, replacing the defaults (e.g. in Docker).
TASK_ROOTS_ENV = "REFACTOR_TASK_ROOTS"


def is_task_dir(path: Path) -> bool:
    return path.is_dir() and (path / TASK_SCENARIO).is_file() and (path / TASK_REPO).is_dir()


def _scan(root: Path) -> dict[str, str]:
    return {
        entry.name: str(entry.resolve())
        for entry in sorted(root.iterdir())
        if is_task_dir(entry)
    }


def _env_paths(name: str) -> list[Path]:
    return [Path(p) for p in os.environ.get(name, "").split(os.pathsep) if p]


def load_task_registry() -> dict[str, str]:
    """Scan the task roots and return {task_slug: absolute_task_dir}."""
    roots = _env_paths(TASK_ROOTS_ENV) or list(DEFAULT_TASK_ROOTS)
    if not any(r.is_dir() for r in roots):
        raise FileNotFoundError(
            f"No task roots found (looked in {[str(r) for r in roots]}). "
            f"Set {TASK_ROOTS_ENV} or check refactor-data/."
        )
    registry: dict[str, str] = {}
    for root in roots:
        if root.is_dir():
            for name, path in _scan(root).items():
                if name in registry:
                    raise ValueError(f"Duplicate task slug '{name}' in {path} and {registry[name]}")
                registry[name] = path
    return registry
