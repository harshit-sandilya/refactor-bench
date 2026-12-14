"""
What the graders need from a working tree: run a command in it, read files,
list its Python files. Implemented by refactoring_environment.workspace.Workspace.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class RunShellParams:
    command: str
    timeout_sec: int = 30
    workdir: str = "."


@dataclass
class ExecutionContext:
    command: str | None = None
    stdout: str | None = None
    stderr: str | None = None
    return_code: int | None = None
    timed_out: bool = False
    run_error: str | None = None


@dataclass
class GraderSpec:
    """One `graders:` entry of scenario.yaml (`lint: {weight: 0.5}` or `lint: 0.5`)."""

    weight: float
    target_coverage: float = 0.80
    config: dict = field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict | float | int) -> GraderSpec:
        if isinstance(raw, (int, float)):
            return cls(weight=float(raw))
        return cls(weight=float(raw.get("weight", 0.0)),
                   target_coverage=float(raw.get("target_coverage", 0.80)),
                   config=raw.get("config", {}) or {})


class Tree(Protocol):
    """A directory the graders analyse (also passed where they expect an executor)."""

    @property
    def root(self) -> Path: ...

    def run(self, params: RunShellParams, env_extra: dict[str, str] | None = None, *,
            max_output_bytes: int | None = ...) -> ExecutionContext: ...

    def read(self, path: str) -> str: ...

    def list_python_files(self, exclude_patterns: list[str] | None = None) -> list[str]: ...
