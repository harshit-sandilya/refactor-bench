"""
Task registry over refactor-data/{train,eval}/<slug>/ (Harbor task folders; see
loader.py for the layout). The tasks live outside this package: OpenEnv only
reads them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .loader import (
    TASK_REFERENCE,
    TASK_REPO,
    TASK_SCENARIO,
    TASK_SOLUTION,
    load_task_registry,
)
from .scenario import ScenarioSpec

TASK_INSTRUCTION = Path("instruction.md")


@dataclass(frozen=True)
class Task:
    name: str
    dir: Path

    @cached_property
    def scenario(self) -> ScenarioSpec:
        return ScenarioSpec.from_yaml(self.dir / TASK_SCENARIO)

    @property
    def repo(self) -> Path:
        """The code to refactor (copied into a fresh workspace per episode)."""
        return self.dir / TASK_REPO

    @property
    def solution(self) -> Path:
        """Reference solution: files that replace or add to the repo's."""
        return self.dir / TASK_SOLUTION

    @property
    def reference(self) -> Path:
        """tests/reference.json {q_noop, q_oracle} (refactor-data/validate.py --write-refs)."""
        return self.dir / TASK_REFERENCE

    @property
    def q_oracle(self) -> float | None:
        return float(json.loads(self.reference.read_text())["q_oracle"]) if self.reference.is_file() else None

    @property
    def split(self) -> str:
        return self.dir.parent.name  # train | eval

    @property
    def instruction(self) -> str:
        """The prompt an agent gets (the same file Harbor sends)."""
        p = self.dir / TASK_INSTRUCTION
        return p.read_text(encoding="utf-8") if p.is_file() else self.scenario.description


class Registry:
    def __init__(self) -> None:
        self._registry: dict[str, str] | None = None

    @property
    def registry(self) -> dict[str, str]:
        if self._registry is None:
            self._registry = load_task_registry()
        return self._registry

    def task(self, name: str) -> Task:
        if name not in self.registry:
            raise KeyError(f"Task {name!r} not found. Available: {sorted(self.registry)}")
        return Task(name, Path(self.registry[name]))

    def names(self, split: str | None = None) -> list[str]:
        return sorted(n for n, d in self.registry.items() if split is None or Path(d).parent.name == split)

    def __contains__(self, name: str) -> bool:
        return name in self.registry


__all__ = ["Registry", "ScenarioSpec", "Task", "TASK_REFERENCE", "TASK_REPO", "TASK_SCENARIO",
           "TASK_SOLUTION", "TASK_INSTRUCTION"]
