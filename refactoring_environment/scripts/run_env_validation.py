#!/usr/bin/env python3
"""
End-to-end environment validation for all refactoring scenarios.

Runs without an LLM: scripted actions exercise reset → observe → edit →
grade → submit for every task.  Use this to verify the environment is
healthy for post-training / evaluation loops.

Usage (from refactoring_environment/):
    uv run python scripts/run_env_validation.py
    # or:
    python scripts/run_env_validation.py
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

# Allow running as a script from the project root or package root.
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT.parent))

from refactoring_environment.environment import RefactorEnvironment
from refactoring_environment.models_internal import RefactorAction
from refactoring_environment.models_internal.actions import ActionType


# ── Golden fixes (preserve public APIs required by task tests) ───────────────

_FIXTURES = Path(__file__).resolve().parent / "fixtures"
LINT_CLEANUP_FIXED = (_FIXTURES / "lint_cleanup_fixed_utils.py").read_text(
    encoding="utf-8"
)

def _step(env: RefactorEnvironment, action_type: str, params: dict):
    action = RefactorAction(action_type=action_type, params=params)
    return env.step(action)


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def validate_task_smoke(task_name: str, target_file: str) -> dict:
    """Reset, observe, edit (noop-safe view), run shell, submit."""
    env = RefactorEnvironment()
    report: dict = {"task": task_name, "ok": False}

    try:
        obs = env.reset(task_name=task_name)
        _assert(obs.task_id == task_name, f"task_id mismatch: {obs.task_id}")
        _assert(obs.episode_id, "missing episode_id")
        _assert(obs.codebase.active_file is not None, "no active file on reset")
        _assert(obs.codebase.file_tree, "empty file tree on reset")
        _assert(len(env.state.baseline_commit) == 40, "invalid baseline commit")

        obs = _step(env, ActionType.list_directory, {"path": ".", "recursive": True})
        _assert(obs.codebase.file_tree, "list_directory returned empty tree")

        obs = _step(env, ActionType.view_file, {"path": target_file})
        _assert(obs.codebase.active_file == target_file, "view_file did not set active")
        _assert(obs.codebase.file_content, "view_file returned no content")

        obs = _step(
            env,
            ActionType.search_codebase,
            {"query": "def ", "file_glob": "*.py", "max_results": 10},
        )
        _assert(obs.codebase.file_content, "search returned empty")

        obs = _step(
            env,
            ActionType.run_shell,
            {"command": "python -m py_compile " + target_file, "timeout_sec": 30},
        )
        _assert(
            obs.execution.return_code == 0,
            f"py_compile failed: {obs.execution.stderr}",
        )

        obs = _step(env, ActionType.submit, {})
        _assert(obs.done is True, "submit did not set done")
        _assert(obs.reward is not None, "submit returned no reward")
        _assert(obs.grader.scores, "submit returned no grader scores")

        report.update(
            {
                "ok": True,
                "reward": obs.reward,
                "scores": dict(obs.grader.scores),
                "feedbacks": list(obs.grader.feedbacks)[:5],
                "tool_errors": list(obs.grader.tool_errors),
            }
        )
    finally:
        if env.sandbox is not None:
            env.sandbox.destroy()

    return report


def validate_lint_cleanup_improvement() -> dict:
    """Apply a full lint fix and require lint score to improve to ~1.0."""
    env = RefactorEnvironment()
    report: dict = {"task": "lint-cleanup-fix", "ok": False}

    try:
        obs = env.reset(task_name="lint-cleanup")
        baseline_obs = _step(
            env,
            ActionType.edit_file,
            {
                "patch": {
                    "path": "utils.py",
                    # First edit with identical content forces a grade at baseline.
                    "new_content": (env.sandbox.root / "utils.py").read_text(
                        encoding="utf-8"
                    ),
                }
            },
        )
        # Re-read original and write the fixed version.
        obs = _step(
            env,
            ActionType.edit_file,
            {"patch": {"path": "utils.py", "new_content": LINT_CLEANUP_FIXED}},
        )
        lint_score = obs.grader.scores.get("lint", 0.0)
        coverage_score = obs.grader.scores.get("coverage", 0.0)

        obs = _step(env, ActionType.submit, {})
        _assert(obs.done, "episode not done after submit")
        _assert(
            lint_score >= 0.9,
            f"expected lint score >= 0.9 after fix, got {lint_score}",
        )
        _assert(
            coverage_score >= 0.9,
            f"expected coverage score >= 0.9 after fix, got {coverage_score}; "
            f"feedback={obs.grader.feedbacks}; errors={obs.grader.errors}; "
            f"tool_errors={obs.grader.tool_errors}",
        )
        _assert(
            not obs.grader.tool_errors,
            f"unexpected tool errors: {obs.grader.tool_errors}",
        )

        report.update(
            {
                "ok": True,
                "reward": obs.reward,
                "scores": dict(obs.grader.scores),
                "baseline_reward": baseline_obs.reward,
            }
        )
    finally:
        if env.sandbox is not None:
            env.sandbox.destroy()

    return report


def validate_all_tasks_cycle() -> dict:
    """Ensure episode_count cycles through all three tasks."""
    env = RefactorEnvironment()
    seen: list[str] = []
    try:
        for i in range(3):
            obs = env.reset(episode_count=i)
            seen.append(obs.task_id)
            if env.sandbox is not None:
                env.sandbox.destroy()
                env.sandbox = None
        _assert(
            set(seen) == {"lint-cleanup", "style-enforcement", "module-decompose"},
            f"episode_count did not cycle all tasks, got {seen}",
        )
        return {"task": "task-cycle", "ok": True, "seen": seen}
    finally:
        if env.sandbox is not None:
            env.sandbox.destroy()


def main() -> int:
    checks = [
        ("lint-cleanup smoke", lambda: validate_task_smoke("lint-cleanup", "utils.py")),
        (
            "style-enforcement smoke",
            lambda: validate_task_smoke("style-enforcement", "data_processor.py"),
        ),
        (
            "module-decompose smoke",
            lambda: validate_task_smoke("module-decompose", "analysis_module.py"),
        ),
        ("lint-cleanup improvement", validate_lint_cleanup_improvement),
        ("task cycle", validate_all_tasks_cycle),
    ]

    failures = 0
    print("=" * 72)
    print("Refactoring Environment Validation")
    print("=" * 72)

    for name, fn in checks:
        print(f"\n→ {name} ...")
        try:
            result = fn()
            status = "PASS" if result.get("ok") else "FAIL"
            print(f"  [{status}] {result}")
            if not result.get("ok"):
                failures += 1
        except Exception as exc:
            failures += 1
            print(f"  [FAIL] {exc}")
            traceback.print_exc()

    print("\n" + "=" * 72)
    if failures:
        print(f"FAILED: {failures} check(s)")
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
