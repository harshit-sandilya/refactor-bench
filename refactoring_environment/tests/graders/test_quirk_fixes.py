"""Regression tests for grader quirks that penalised correct code (refactor-data/GRADER_NOTES.md)."""

from __future__ import annotations

from refactoring_environment.graders import GraderSpec
from refactoring_environment.graders.types import StyleGrader, SymbolGrader
from refactoring_environment.graders.types.base import BaseGrader
from refactoring_environment.workspace import Workspace


def _style_rules(tmp_path, code: str) -> dict[str, int]:
    (tmp_path / "m.py").write_text(code)
    with Workspace(tmp_path, git=False) as ws:
        return StyleGrader(GraderSpec(1.0), ws, ws).baseline_metrics["by_rule"]


def test_decorated_and_commented_defs_are_not_f002(tmp_path):
    code = ('"""Module."""\n\nimport functools\n\n\n@functools.cache\ndef f() -> int:\n'
            '    """F."""\n    return 1\n\n\n# helper\ndef g() -> int:\n    """G."""\n    return 2\n')
    assert _style_rules(tmp_path, code).get("F002", 0) == 0


def test_missing_blank_lines_before_decorator_still_f002(tmp_path):
    code = '"""Module."""\nimport functools\n@functools.cache\ndef f() -> int:\n    """F."""\n    return 1\n'
    assert _style_rules(tmp_path, code).get("F002", 0) == 1


def test_stdlib_modules_group_as_stdlib(tmp_path):
    # decimal/fractions/csv/string were missing from the old hand-written list (I005)
    code = '"""Module."""\n\nimport csv\nimport decimal\nimport fractions\nimport string\n\nimport yaml\n'
    assert _style_rules(tmp_path, code).get("I005", 0) == 0


def test_future_import_is_not_dead_code(tmp_path):
    (tmp_path / "m.py").write_text("from __future__ import annotations\n\n\ndef f(x: int) -> int:\n    return x\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_m.py").write_text("from m import f\n\n\ndef test_f():\n    assert f(1) == 1\n")
    with Workspace(tmp_path, git=False) as ws:
        kinds = SymbolGrader(GraderSpec(1.0), ws, ws).baseline_metrics.get("by_kind", {})
    assert kinds.get("unused_import", 0) == 0


def test_signed_delta():
    d = BaseGrader._delta_score
    assert d(10, 0) == 1.0 and d(10, 5) == 0.5 and d(10, 10) == 0.0
    assert d(0, 0) == 0.0                     # nothing to fix: no free points
    assert d(10, 12) == -0.2                  # proportional regression
    assert d(0, 1) == -0.2                    # one slip on a clean grader: 1/REGRESSION_FLOOR
    assert d(2, 100) == -1.0                  # clipped
