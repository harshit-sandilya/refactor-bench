#!/usr/bin/env python3
"""
How much reward does one small correct change earn?

For each task, the reference solution is cut into atomic changes (each contiguous
changed block of each file, plus each new file) and graded with the real
environment reward:

  solo        each change applied alone to the untouched repo
  cumulative  changes applied one after another in file order

A task gives dense signal if most solo changes score > 0. It is sparse if they
score 0 (no credit until a large edit is complete) or −1 (a change that is
correct as part of the whole breaks behaviour on its own).

  uv run --project refactoring_environment python scripts/reward_granularity.py [task ...] \
      [--out results/analysis/reward_granularity.json]
"""

from __future__ import annotations

import argparse
import difflib
import json
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from refactoring_environment.grading import TaskGrader  # noqa: E402
from refactoring_environment.tasks import Registry  # noqa: E402

DATA = ROOT / "refactor-data"


def atomic_changes(task_dir: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """→ (original files, [(path, file content with only this change applied)])."""
    repo, sol = task_dir / "environment/repo", task_dir / "solution/files"
    orig, changes = {}, []
    for p in sorted(sol.rglob("*")):
        if not p.is_file() or any(part.startswith(".") or part == "__pycache__" for part in p.parts):
            continue
        rel = str(p.relative_to(sol))
        new = p.read_text()
        o = repo / rel
        if not o.exists():
            changes.append((rel, new))
            continue
        old = o.read_text()
        orig[rel] = old
        a, b = old.splitlines(keepends=True), new.splitlines(keepends=True)
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag != "equal":
                changes.append((rel, "".join(a[:i1] + b[j1:j2] + a[i2:])))
    return orig, changes


class Grader:
    """Grades {path: content} overrides of the task repo with grading.TaskGrader."""

    def __init__(self, task: str):
        t = Registry().task(task)
        self.repo = t.repo
        self.g = TaskGrader(t.repo, t.scenario, t.q_oracle)
        self._tmp = Path(tempfile.mkdtemp(prefix="granularity_"))

    def grade(self, files: dict[str, str | None]) -> float:
        tree = self._tmp / "tree"
        shutil.rmtree(tree, ignore_errors=True)
        shutil.copytree(self.repo, tree)
        for rel, content in files.items():
            fp = tree / rel
            if content is None:
                fp.unlink(missing_ok=True)
            else:
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(content)
        return self.g.grade(tree).reward

    def close(self) -> None:
        self.g.close()
        shutil.rmtree(self._tmp, ignore_errors=True)


def measure(task_dir: Path) -> dict:
    task = task_dir.name
    orig, changes = atomic_changes(task_dir)
    g = Grader(task)
    t0 = time.time()
    solo = [g.grade({path: content}) for path, content in changes]
    # cumulative: merge changes per file in order by re-diffing against the solution
    sol = task_dir / "solution/files"
    state = dict(orig)
    cum = []
    for path, _ in changes:
        new_full = (sol / path).read_text()
        cur = state.get(path)
        if cur is None:
            state[path] = new_full
        else:
            # apply the next not-yet-applied changed block of this file
            a, b = cur.splitlines(keepends=True), new_full.splitlines(keepends=True)
            ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
                   if o[0] != "equal"]
            _, i1, i2, j1, j2 = ops[0]
            state[path] = "".join(a[:i1] + b[j1:j2] + a[i2:])
        cum.append(g.grade(dict(state)))
    g.close()
    n = len(solo)
    return {
        "task": task, "split": task_dir.parent.name, "changes": n,
        "solo_positive": sum(r > 0 for r in solo) / n, "solo_zero": sum(r == 0 for r in solo) / n,
        "solo_broken": sum(r <= -1 for r in solo) / n,
        "solo_negative": sum(-1 < r < 0 for r in solo) / n,
        "solo_mean_positive": statistics.fmean([r for r in solo if r > 0]) if any(r > 0 for r in solo) else 0.0,
        "solo_max": max(solo),
        "cum_quartiles": [cum[max(0, round(q * n) - 1)] for q in (0.25, 0.5, 0.75, 1.0)],
        "cum_broken_steps": sum(r <= -1 for r in cum) / n,
        "solo": solo, "cumulative": cum, "sec": round(time.time() - t0, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="*")
    ap.add_argument("--out", type=Path, default=ROOT / "results/analysis/reward_granularity.json")
    args = ap.parse_args()
    dirs = [d for s in ("train", "eval") for d in sorted((DATA / s).iterdir()) if d.is_dir()]
    if args.tasks:
        dirs = [d for d in dirs if d.name in args.tasks]
    rows = []
    for d in dirs:
        r = measure(d)
        rows.append(r)
        print(f"{r['split']:5} {r['task']:28} n={r['changes']:3}  solo: +{r['solo_positive']:.0%} "
              f"0:{r['solo_zero']:.0%} broken:{r['solo_broken']:.0%} neg:{r['solo_negative']:.0%} "
              f"(mean+ {r['solo_mean_positive']:.3f}, max {r['solo_max']:+.2f})  cumulative@25/50/75/100%: "
              + " ".join(f"{x:+.2f}" for x in r["cum_quartiles"])
              + f"  broken steps {r['cum_broken_steps']:.0%}  [{r['sec']}s]", flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
