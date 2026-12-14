"""
A task's tests/scenario.yaml: identity, budget, graders, invariants.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from ..graders._shell import GraderSpec
from .invariant import AnyInvariant, build_invariant


@dataclass(frozen=True)
class ScenarioSpec:
    slug: str
    name: str
    description: str
    max_steps: int                      # agent turn budget
    graders: dict[str, GraderSpec]      # grader_id → weight (+ config)
    invariants: list[AnyInvariant]
    test_paths: list[str]
    split: str = "train"                # "train" | "eval"
    difficulty: str = "medium"

    @property
    def task_id(self) -> str:
        return self.slug

    def check_invariants(self, root: Path, changed: set[str]) -> list[str]:
        """Violated invariant messages; `changed` = paths that differ from the
        untouched repo (added, modified or deleted)."""
        out: list[str] = []
        for inv in self.invariants:
            out += inv.check(str(root), changed)
        return out

    @classmethod
    def from_yaml(cls, path: str | Path) -> ScenarioSpec:
        path = Path(path).resolve()
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"{path} did not parse to a mapping")
        graders = raw.get("graders") or {}
        if not isinstance(graders, dict) or not graders:
            raise ValueError(f"{path}: `graders` must be a non-empty mapping")
        return cls(
            slug=str(raw["slug"]),
            name=str(raw["name"]),
            description=str(raw.get("description", "")),
            max_steps=int(raw.get("max_steps", 20)),
            graders={gid: GraderSpec.from_raw(v) for gid, v in graders.items()},
            invariants=[build_invariant(i) for i in raw.get("invariants") or []],
            test_paths=[str(p) for p in raw.get("test_paths") or ["tests/"]],
            split=str(raw.get("split", "train")),
            difficulty=str(raw.get("difficulty", "medium")),
        )
