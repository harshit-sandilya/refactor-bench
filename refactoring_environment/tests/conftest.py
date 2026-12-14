"""Shared fixtures: the task registry over refactor-data/ and tree helpers."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from refactoring_environment.tasks import Registry

REGISTRY = Registry()
ALL_TASKS = REGISTRY.names()


@pytest.fixture(scope="session")
def registry() -> Registry:
    return REGISTRY


def copy_repo(task, dst: Path, with_solution: bool = False) -> Path:
    """The task's untouched repo (optionally with the reference solution applied) at dst."""
    shutil.copytree(task.repo, dst)
    if with_solution:
        shutil.copytree(task.solution, dst, dirs_exist_ok=True)
    return dst
