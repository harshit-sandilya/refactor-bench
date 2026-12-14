#!/usr/bin/env python3
"""
refactor-check: what an agent can find out about its work, without the score.

    refactor-check            run in the repo: compile errors, test results vs. the
                              untouched repo, lint violations (exit 0 = all green)
    refactor-check --record-baseline FILE   store the untouched repo's test counts
                                            (done once when the task image is built)

It reports the same facts the reward is gated on (does every file compile, do as
many tests pass as before) and the lint rules the lint grader counts
(ruff --select F,E,W,B on non-test files), but never the reward or grader scores.

Standard library only: build.py copies this file into every task image as
/usr/local/bin/refactor-check, and the OpenEnv environment calls run_checks().
The baseline file is read from $REFACTOR_CHECK_BASELINE
(default /opt/refactor-check/baseline.json).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_BASELINE = Path("/opt/refactor-check/baseline.json")
RUFF_RULES = "F,E,W,B"
MAX_LISTED = 40
_SKIP = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".venv"}


@dataclass
class CheckResult:
    compile_errors: list[str] = field(default_factory=list)     # "path:line: message"
    tests_passed: int | None = None
    tests_total: int | None = None
    tests_error: str | None = None                              # suite could not run
    failing_tests: list[str] = field(default_factory=list)
    baseline_passed: int | None = None
    baseline_total: int | None = None
    lint: list[str] = field(default_factory=list)               # "path:line:col: CODE message"

    @property
    def green(self) -> bool:
        if self.compile_errors or self.tests_error:
            return False
        if self.baseline_passed is not None and (self.tests_passed or 0) < self.baseline_passed:
            return False
        return True

    def render(self) -> str:
        lines = []
        if self.compile_errors:
            lines.append(f"COMPILE: {len(self.compile_errors)} file(s) do not compile")
            lines += [f"  {e}" for e in self.compile_errors[:MAX_LISTED]]
        else:
            lines.append("COMPILE: ok")
        before = (f" (before your changes: {self.baseline_passed}/{self.baseline_total})"
                  if self.baseline_passed is not None else "")
        if self.tests_error:
            lines.append(f"TESTS: the test suite could not run{before}\n  {self.tests_error}")
        elif self.tests_total is not None:
            lines.append(f"TESTS: {self.tests_passed}/{self.tests_total} pass{before}")
            lines += [f"  FAILED {t}" for t in self.failing_tests[:MAX_LISTED]]
        lines.append(f"LINT (ruff --select {RUFF_RULES}, non-test files): {len(self.lint)} violation(s)")
        lines += [f"  {v}" for v in self.lint[:MAX_LISTED]]
        if len(self.lint) > MAX_LISTED:
            lines.append(f"  ... {len(self.lint) - MAX_LISTED} more")
        lines.append("STATUS: " + ("green" if self.green else
                                   "RED (behaviour must be preserved: fix this or undo the change, "
                                   "e.g. `git checkout -- <file>`)"))
        return "\n".join(lines)


def _py_files(root: Path, tests: bool | None = None) -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP and not d.startswith("."))
        for f in sorted(filenames):
            if f.endswith(".py"):
                rel = (Path(dirpath) / f).relative_to(root).as_posix()
                is_test = rel.startswith("tests/") or "/tests/" in rel or f.startswith("test_") or f.endswith("_test.py")
                if tests is None or tests == is_test:
                    out.append(rel)
    return out


def _compile_errors(root: Path) -> list[str]:
    errs = []
    for rel in _py_files(root):
        try:
            compile((root / rel).read_text(encoding="utf-8", errors="replace"), rel, "exec")
        except SyntaxError as exc:
            errs.append(f"{rel}:{exc.lineno}: {exc.msg}")
        except ValueError as exc:
            errs.append(f"{rel}: {exc}")
    return errs


def _run(cmd: list[str], root: Path, timeout: int = 180) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=timeout, env=env)


def run_tests(root: Path, python: str = sys.executable) -> tuple[int | None, int | None, str | None, list[str]]:
    """→ (passed, total, error, failing test ids). error = the suite could not run."""
    if not (root / "tests").is_dir():
        return None, None, None, []
    try:
        p = _run([python, "-m", "pytest", "-q", "-rf", "--tb=no", "-p", "no:cacheprovider", "tests"], root)
    except subprocess.TimeoutExpired:
        return None, None, "pytest timed out", []
    out = p.stdout + p.stderr
    counts = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|error|errors)\b", out)}
    passed = counts.get("passed", 0)
    failed = counts.get("failed", 0)
    errors = counts.get("error", 0) + counts.get("errors", 0)
    if p.returncode not in (0, 1) or (passed + failed + errors == 0):
        tail = "\n  ".join(out.strip().splitlines()[-8:])
        return None, None, tail or f"pytest exited with code {p.returncode}", []
    failing = re.findall(r"^(?:FAILED|ERROR) (\S+)", out, re.M)
    return passed, passed + failed + errors, None, failing


def run_lint(root: Path, python: str = sys.executable) -> list[str]:
    files = _py_files(root, tests=False)
    if not files:
        return []
    try:
        p = _run([python, "-m", "ruff", "check", "--no-cache", "--select", RUFF_RULES,
                  "--output-format", "concise", *files], root, timeout=60)
    except subprocess.TimeoutExpired:
        return ["ruff timed out"]
    return [ln for ln in p.stdout.splitlines() if re.match(r"^\S+:\d+:\d+: ", ln)]


def run_checks(root: Path, baseline: dict | None = None, python: str = sys.executable) -> CheckResult:
    root = Path(root)
    r = CheckResult(compile_errors=_compile_errors(root))
    r.tests_passed, r.tests_total, r.tests_error, r.failing_tests = run_tests(root, python)
    r.lint = run_lint(root, python)
    if baseline:
        r.baseline_passed, r.baseline_total = baseline.get("tests_passed"), baseline.get("tests_total")
    return r


def record_baseline(root: Path, python: str = sys.executable) -> dict:
    passed, total, error, _ = run_tests(Path(root), python)
    return {"tests_passed": passed, "tests_total": total, "tests_error": error}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="refactor-check", description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--record-baseline", type=Path, metavar="FILE")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)
    if args.record_baseline:
        args.record_baseline.parent.mkdir(parents=True, exist_ok=True)
        args.record_baseline.write_text(json.dumps(record_baseline(args.root)))
        return 0
    bpath = Path(os.environ.get("REFACTOR_CHECK_BASELINE", DEFAULT_BASELINE))
    baseline = json.loads(bpath.read_text()) if bpath.is_file() else None
    r = run_checks(args.root, baseline)
    print(json.dumps(asdict(r) | {"green": r.green}) if args.json else r.render())
    return 0 if r.green else 1


if __name__ == "__main__":
    raise SystemExit(main())
