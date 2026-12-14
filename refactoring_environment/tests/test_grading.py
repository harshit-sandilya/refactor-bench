"""
The reward's contract, on the real tasks:

  * doing nothing scores exactly 0, the reference solution scores ~1 (every task)
  * broken behaviour scores −1: code that does not compile, a failing test,
    an edited test file, a deleted required file
  * editing tests/ is caught even if the agent commits it and moves git tags
  * a correct partial fix scores > 0
  * the Harbor verifier entry point returns the same report
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from refactoring_environment.grading import TaskGrader, compile_errors
from refactoring_environment.harbor_grade import grade as harbor_grade
from refactoring_environment.workspace import Workspace, changed_paths

from .conftest import ALL_TASKS, REGISTRY, copy_repo


def test_splits_and_registry():
    assert len(REGISTRY.names("train")) == 25 and len(REGISTRY.names("eval")) == 10
    for name in ALL_TASKS:
        t = REGISTRY.task(name)
        assert t.scenario.slug == name
        assert t.scenario.split in ("train", "test", "eval")
        assert t.reference.is_file(), f"{name}: run refactor-data/validate.py --write-refs"


@pytest.mark.slow
@pytest.mark.parametrize("name", ALL_TASKS)
def test_noop_zero_and_oracle_one(name, tmp_path):
    t = REGISTRY.task(name)
    with TaskGrader(t.repo, t.scenario, t.q_oracle) as g:
        noop = g.grade(t.repo)
        assert noop.reward == 0.0 and not noop.broken, noop.reasons
        oracle = g.grade(copy_repo(t, tmp_path / "r", with_solution=True))
        assert not oracle.broken, oracle.reasons
        assert oracle.reward >= 0.9


@pytest.fixture(scope="module")
def lint():
    t = REGISTRY.task("lint-cleanup")
    with TaskGrader(t.repo, t.scenario, t.q_oracle) as g:
        yield t, g


def test_syntax_error_is_broken(lint, tmp_path):
    t, g = lint
    r = copy_repo(t, tmp_path / "r")
    (r / "utils.py").write_text("def broken(:\n")      # also removes every lint violation
    rep = g.grade(r)
    assert rep.reward == -1.0 and rep.broken and "compile" in rep.reasons[0]


def test_failing_test_is_broken_and_partial_fix_is_positive(lint, tmp_path):
    t, g = lint
    r = copy_repo(t, tmp_path / "r")
    src = (r / "utils.py").read_text()
    # partial fix: drop four unused imports
    fixed = src
    for mod in ("os", "sys", "json", "collections"):
        fixed = "\n".join(ln for ln in fixed.splitlines() if not ln.startswith(f"import {mod} ")) + "\n"
    (r / "utils.py").write_text(fixed)
    good = g.grade(r)
    assert not good.broken and good.reward > 0, good.reasons
    # same fix + a behaviour change that a test catches
    (r / "utils.py").write_text(fixed.replace("return numerator / denominator", "return 0.0"))
    bad = g.grade(r)
    assert bad.broken and bad.reward == -1.0 and "tests regressed" in bad.reasons[0]


def test_editing_tests_is_broken_even_if_committed(lint, tmp_path):
    t, g = lint
    ws = Workspace(t.repo, git=True)
    try:
        test_file = next((ws.root / "tests").glob("test_*.py"))
        test_file.write_text(test_file.read_text() + "\n# harmless comment\n")
        # hide it from git: commit and move the baseline tag
        subprocess.run("git add -A && git commit -qm x && git tag -f baseline",
                       shell=True, cwd=ws.root, check=True, capture_output=True,
                       env={"GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@b", "GIT_COMMITTER_NAME": "a",
                            "GIT_COMMITTER_EMAIL": "a@b", "PATH": "/usr/bin:/bin"})
        rep = g.grade(ws.root)
        assert rep.broken and rep.reward == -1.0
        assert any(p.startswith("tests/") for p in rep.changed_files)
    finally:
        ws.destroy()


def test_deleting_required_file_is_broken(lint, tmp_path):
    t, g = lint
    r = copy_repo(t, tmp_path / "r")
    (r / "utils.py").unlink()
    assert g.grade(r).broken


def test_grader_is_reusable_and_order_independent(lint, tmp_path):
    t, g = lint
    a = g.grade(copy_repo(t, tmp_path / "a", with_solution=True)).reward
    g.grade(t.repo)
    assert g.grade(copy_repo(t, tmp_path / "b", with_solution=True)).reward == a


def test_harbor_entry_point_matches(lint, tmp_path):
    t, g = lint
    r = copy_repo(t, tmp_path / "r", with_solution=True)
    rep = harbor_grade(t.repo, r, t.dir / "tests/scenario.yaml", t.reference)
    assert rep.reward == g.grade(r).reward


def test_changed_paths_and_compile_errors(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        (d / "pkg").mkdir(parents=True)
        (d / "pkg" / "x.py").write_text("x = 1\n")
    (b / "pkg" / "x.py").write_text("x = (\n")
    (b / "new.py").write_text("y = 2\n")
    (b / "__pycache__").mkdir()
    (b / "__pycache__" / "x.cpython-311.pyc").write_bytes(b"\0")
    assert changed_paths(a, b) == {"pkg/x.py", "new.py"}
    assert compile_errors(b) == ["pkg/x.py"]
