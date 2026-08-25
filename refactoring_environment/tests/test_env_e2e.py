"""
pytest entry-point for full environment validation across all tasks.

These exercise reset → observe → edit → grade → submit without an LLM,
so CI / local post-training setup can confirm the env is healthy.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from run_env_validation import (  # noqa: E402
    validate_all_tasks_cycle,
    validate_lint_cleanup_improvement,
    validate_task_smoke,
)


@pytest.mark.parametrize(
    "task_name,target_file",
    [
        ("lint-cleanup", "utils.py"),
        ("style-enforcement", "data_processor.py"),
        ("module-decompose", "analysis_module.py"),
    ],
)
def test_task_smoke(task_name: str, target_file: str) -> None:
    result = validate_task_smoke(task_name, target_file)
    assert result["ok"] is True
    assert result["scores"]
    assert not result["tool_errors"]


def test_lint_cleanup_improvement() -> None:
    result = validate_lint_cleanup_improvement()
    assert result["ok"] is True
    assert result["scores"]["lint"] >= 0.9
    assert result["scores"]["coverage"] >= 0.9


def test_task_cycle() -> None:
    result = validate_all_tasks_cycle()
    assert result["ok"] is True
    assert set(result["seen"]) == {
        "lint-cleanup",
        "style-enforcement",
        "module-decompose",
    }
