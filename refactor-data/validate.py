#!/usr/bin/env python3
"""
Quality and leakage gate for refactor-data tasks. A task is accepted only if:

  structure  scenario slug == folder, split matches folder, sources present
  baseline   the repo's own test suite passes before any change
  headroom   reference quality − untouched quality >= 0.40      (the task measures something)
  oracle     the reference solution is not broken and scores >= 0.90 (≈ 1 by construction)
  noop       submitting the untouched repo scores 0 (|reward| < 0.01)
  leakage    (train tasks) no source file shares more than 20% of its 8-line
             shingles, or any identifier set overlap > 50%, with any eval task

  uv run --project refactoring_environment python refactor-data/validate.py [slug ...] [--write-refs]
  (no slugs = every task; exit code 1 if any task fails)

--write-refs writes each task's tests/reference.json ({q_noop, q_oracle}: raw grader
quality of the untouched repo and of the reference solution). The reward maps
q_noop → 0 and q_oracle → 1. refactor-data/references.json collects them all.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

DATA = Path(__file__).resolve().parent

SPLIT = {"train": "train", "eval": "test"}
# Eval tasks whose baseline ships failing tests on purpose (stated in their text).
BASELINE_FAILS_BY_DESIGN = {"style-enforcement", "module-decompose"}


def task_dirs(slugs: list[str]) -> list[Path]:
    out = []
    for split in SPLIT:
        for p in sorted((DATA / split).glob("*/tests/scenario.yaml")):
            if not slugs or p.parents[1].name in slugs:
                out.append(p.parents[1])
    return out


def src_files(task: Path) -> dict[str, str]:
    repo = task / "environment" / "repo"
    return {
        str(p.relative_to(repo)): p.read_text(errors="replace")
        for p in repo.rglob("*.py")
        if "__pycache__" not in p.parts
    }


def shingles(text: str, k: int = 8) -> set[str]:
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith("#")]
    return {"\n".join(lines[i:i + k]) for i in range(max(0, len(lines) - k + 1))}


def identifiers(text: str) -> set[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set(re.findall(r"\b[A-Za-z_]\w{3,}\b", text))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
    return {n for n in names if len(n) > 3 and not n.startswith("test")}


def leakage(task: Path, eval_tasks: list[Path]) -> list[str]:
    problems = []
    mine = src_files(task)
    for ev in eval_tasks:
        for ef, etext in src_files(ev).items():
            es, eids = shingles(etext), identifiers(etext)
            for f, text in mine.items():
                s = shingles(text)
                if s and es and len(s & es) / len(s) > 0.20:
                    problems.append(f"{f} shares {len(s & es)}/{len(s)} 8-line blocks with eval {ev.name}/{ef}")
                ids = identifiers(text)
                if len(ids) >= 6 and eids and len(ids & eids) / len(ids) > 0.50:
                    problems.append(f"{f} reuses {len(ids & eids)}/{len(ids)} identifiers of eval {ev.name}/{ef}")
    return problems


def grade_noop_and_oracle(task: Path, q_oracle: float | None):
    """GradeReports of the untouched repo and of the reference solution, with the
    same grader the environment and the Harbor verifier use."""
    import shutil
    import tempfile

    from refactoring_environment.grading import TaskGrader
    from refactoring_environment.tasks import ScenarioSpec

    repo = task / "environment" / "repo"
    with tempfile.TemporaryDirectory() as tmp, \
            TaskGrader(repo, ScenarioSpec.from_yaml(task / "tests" / "scenario.yaml"), q_oracle) as g:
        fin = Path(tmp) / "repo"
        shutil.copytree(repo, fin)
        shutil.copytree(task / "solution" / "files", fin, dirs_exist_ok=True)
        return g.grade(repo), g.grade(fin)


def check(task: Path, eval_tasks: list[Path], refs: dict | None = None) -> list[str]:
    problems: list[str] = []
    split_dir = task.parent.name
    spec = yaml.safe_load((task / "tests" / "scenario.yaml").read_text())
    if spec.get("slug") != task.name:
        problems.append(f"slug {spec.get('slug')!r} != folder {task.name!r}")
    if spec.get("split") != SPLIT[split_dir]:
        problems.append(f"split {spec.get('split')!r} but folder is {split_dir}/")
    for need in ("environment/repo/tests", "solution/files"):
        if not (task / need).is_dir():
            problems.append(f"missing {need}/")
    if problems:
        return problems

    if task.name not in BASELINE_FAILS_BY_DESIGN:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                           cwd=task / "environment" / "repo", env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            problems.append("baseline tests fail:\n" + r.stdout[-1500:])

    ref_file = task / "tests" / "reference.json"
    if refs is not None:
        g_noop, g_orc = grade_noop_and_oracle(task, None)
        if g_orc.broken:
            problems.append(f"reference solution breaks behaviour: {g_orc.reasons}")
        ref = {"q_noop": round(g_noop.quality, 4), "q_oracle": round(g_orc.quality, 4)}
        if ref["q_oracle"] - ref["q_noop"] < 0.40:
            problems.append(f"headroom q_oracle−q_noop = {ref['q_oracle'] - ref['q_noop']:.3f} < 0.40")
        ref_file.write_text(json.dumps(ref) + "\n")
        refs[task.name] = ref
    if not ref_file.is_file():
        return problems + ["no tests/reference.json (run with --write-refs)"]

    noop, oracle = grade_noop_and_oracle(task, float(json.loads(ref_file.read_text())["q_oracle"]))
    if noop.broken or abs(noop.reward) > 0.01:
        problems.append(f"noop scores {noop.reward:.3f}, expected 0 ({noop.reasons})")
    if oracle.broken or oracle.reward < 0.90:
        problems.append(f"oracle scores {oracle.reward:.3f} < 0.90; per grader {oracle.scores}; "
                        f"reasons {oracle.reasons[:4]}")
    if split_dir == "train":
        problems += leakage(task, eval_tasks)
    print(f"{task.parent.name}/{task.name}: noop={noop.reward:.3f} oracle={oracle.reward:.3f} "
          f"→ {'OK' if not problems else 'FAIL'}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--write-refs", action="store_true")
    args = ap.parse_args()
    refs_path = DATA / "references.json"
    refs = (json.loads(refs_path.read_text()) if refs_path.is_file() and args.slugs else {}) if args.write_refs else None
    eval_tasks = task_dirs([])
    eval_tasks = [t for t in eval_tasks if t.parent.name == "eval"]
    failed = 0
    for task in task_dirs(args.slugs):
        problems = check(task, eval_tasks, refs)
        for p in problems:
            print(f"   - {p}")
        failed += bool(problems)
    if refs is not None:
        refs_path.write_text(json.dumps(dict(sorted(refs.items())), indent=2) + "\n")
    print(f"{failed} task(s) failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
