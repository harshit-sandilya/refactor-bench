"""OpenEnv episode flow: reset → tools → submit / budget → graded."""

from __future__ import annotations

import pytest

from refactoring_environment import RefactorAction as A
from refactoring_environment import RefactorEnvironment
from refactoring_environment.check import run_checks
from refactoring_environment.tasks import Registry


@pytest.fixture
def env():
    e = RefactorEnvironment()
    yield e
    e.close()


def test_reset_gives_prompt_tools_and_git_workspace(env):
    o = env.reset(task_name="lint-cleanup")
    assert not o.done and o.reward is None and o.step == 0 and o.max_steps == 15
    assert "lint" in o.prompt.lower() and [t["function"]["name"] for t in o.tools][-1] == "submit"
    out = env.step(A(tool="bash", args={"command": "git tag && git status --porcelain"})).output
    assert out.strip() == "baseline"
    assert env.state.task_id == "lint-cleanup" and env.state.step_count == 1


def test_reset_by_split_and_seed(env):
    eval_tasks = Registry().names("eval")
    assert env.reset(split="eval", seed=3).task_id == eval_tasks[3]


def test_submit_untouched_scores_zero(env):
    env.reset(task_name="lint-cleanup")
    o = env.step(A(tool="submit"))
    assert o.done and o.reward == 0.0 and o.grade["broken"] is False
    with pytest.raises(RuntimeError):
        env.step(A(tool="check"))


def test_partial_fix_then_submit(env):
    env.reset(task_name="lint-cleanup")
    r = env.step(A(tool="edit", args={"path": "utils.py", "edits": [
        {"oldText": "import os  # F401 – imported but never used\n", "newText": ""}]}))
    assert not r.is_error
    chk = env.step(A(tool="bash", args={"command": "refactor-check"})).output
    assert "TESTS: 23/23 pass (before your changes: 23/23)" in chk and "STATUS: green" in chk and not env.step(A(tool="check")).is_error
    assert env.step(A(tool="check")).output == chk
    o = env.step(A(tool="submit"))
    assert o.reward > 0 and o.grade["changed_files"] == ["utils.py"]


def test_breaking_change_is_red_and_minus_one(env):
    env.reset(task_name="lint-cleanup")
    env.step(A(tool="write", args={"path": "utils.py", "content": "def f(:\n"}))
    assert "STATUS: RED" in env.step(A(tool="check")).output
    assert env.step(A(tool="submit")).reward == -1.0


def test_turn_budget_submits(env):
    o = env.reset(task_name="lint-cleanup")
    for _ in range(o.max_steps):
        o = env.step(A(tool="bash", args={"command": "true"}))
    assert o.done and o.reward == 0.0 and "turn budget" in o.output


def test_missing_argument_is_a_tool_error(env):
    env.reset(task_name="lint-cleanup")
    o = env.step(A(tool="read", args={}))
    assert o.is_error and "path" in o.output and not o.done


def test_check_baseline_counts_on_failing_by_design_task():
    t = Registry().task("style-enforcement")   # ships with failing tests on purpose
    from refactoring_environment.check import record_baseline
    base = record_baseline(t.repo)
    r = run_checks(t.repo, base)
    assert r.tests_passed == base["tests_passed"] < base["tests_total"] and r.green
