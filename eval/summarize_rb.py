#!/usr/bin/env python3
"""
Refactor Bench metrics from rollouts.jsonl (train/rollouts.py --split eval).

Score of an episode = the task reward: 0 = submitting the untouched repo,
1 = the reference solution, −1 = behaviour broken. An episode that crashed
(harness or infrastructure error, no reward) scores 0 and is counted in `errors`.

  score        macro mean over tasks (each task weighs the same), with a 95% CI
               from a two-level bootstrap (resample tasks, then episodes per task)
  solved       share of episodes with score ≥ 0.8
  improved     share with score > 0 (better code, behaviour intact)
  broken       share with score = −1
  by group     tasks grouped by how dense their reward is
               (results/analysis/reward_granularity.json, scripts/reward_granularity.py):
               dense = most single correct changes already score > 0;
               all-or-nothing = no reward until the whole refactor is consistent;
               partial = in between
  unseen       module-decompose and snake-case-rename have no training counterpart

  python eval/summarize_rb.py results/refactor_bench/base-sampled [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOLVED = 0.8
UNSEEN = {"module-decompose", "snake-case-rename"}


def task_groups() -> dict[str, str]:
    p = ROOT / "results" / "analysis" / "reward_granularity.json"
    if not p.is_file():
        return {}
    out = {}
    for r in json.loads(p.read_text()):
        q = r["cum_quartiles"][:3]
        if all(x <= -1 for x in q):
            out[r["task"]] = "all-or-nothing"
        elif r["solo_positive"] >= 0.5 and r["cum_broken_steps"] <= 0.15:
            out[r["task"]] = "dense"
        else:
            out[r["task"]] = "partial"
    return out


def score(e: dict) -> float:
    return float(e["reward"]) if e.get("reward") is not None else 0.0


def macro(by_task: dict[str, list[float]]) -> float:
    return statistics.fmean(statistics.fmean(v) for v in by_task.values())


def bootstrap_ci(by_task: dict[str, list[float]], n: int = 2000, seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    tasks = list(by_task)
    stats = []
    for _ in range(n):
        pick = [by_task[rng.choice(tasks)] for _ in tasks]
        stats.append(statistics.fmean(statistics.fmean(rng.choice(v) for _ in v) for v in pick))
    stats.sort()
    return stats[int(0.025 * n)], stats[int(0.975 * n) - 1]


def rates(eps: list[dict]) -> dict:
    n = len(eps)
    return {"solved": sum(score(e) >= SOLVED for e in eps) / n,
            "improved": sum(score(e) > 0 for e in eps) / n,
            "broken": sum(bool(e.get("broken")) for e in eps) / n,
            "errors": sum(bool(e.get("error")) for e in eps) / n}


def summarize(eps: list[dict]) -> dict:
    groups = task_groups()
    by_task: dict[str, list[dict]] = defaultdict(list)
    for e in eps:
        by_task[e["task"]].append(e)
    scores = {t: [score(e) for e in v] for t, v in by_task.items()}
    lo, hi = bootstrap_ci(scores) if scores else (None, None)
    per_task = {t: {"n": len(v), "score": round(statistics.fmean(scores[t]), 3),
                    "group": groups.get(t), **{k: round(x, 3) for k, x in rates(v).items()}}
                for t, v in sorted(by_task.items())}
    by_group: dict[str, dict] = {}
    for name, members in [("dense", {t for t in by_task if groups.get(t) == "dense"}),
                          ("partial", {t for t in by_task if groups.get(t) == "partial"}),
                          ("all-or-nothing", {t for t in by_task if groups.get(t) == "all-or-nothing"}),
                          ("seen categories", set(by_task) - UNSEEN),
                          ("unseen categories", set(by_task) & UNSEEN)]:
        if members:
            sub = {t: scores[t] for t in members}
            by_group[name] = {"tasks": sorted(members), "score": round(macro(sub), 3),
                              **{k: round(x, 3) for k, x in rates([e for t in members for e in by_task[t]]).items()}}
    stats = [e.get("stats") or {} for e in eps]
    return {
        "episodes": len(eps), "tasks": len(by_task),
        "score": round(macro(scores), 3) if scores else None,
        "score_ci95": [round(lo, 3), round(hi, 3)] if scores else None,
        **{k: round(x, 3) for k, x in rates(eps).items()},
        "mean_turns": round(statistics.fmean(s.get("assistant_turns", 0) for s in stats), 1) if stats else None,
        "mean_tool_errors": round(statistics.fmean(s.get("tool_errors", 0) for s in stats), 2) if stats else None,
        "by_group": by_group, "per_task": per_task,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path, help="dir with rollouts.jsonl (or the file)")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    f = args.run / "rollouts.jsonl" if args.run.is_dir() else args.run
    eps = [json.loads(l) for l in f.open() if l.strip()]
    if any(e.get("split") != "eval" for e in eps):
        raise SystemExit("Refactor Bench numbers come from eval tasks only")
    s = summarize(eps)
    out = args.json or (f.parent / "rb_summary.json")
    out.write_text(json.dumps(s, indent=2))
    print(f"{'task':28} {'n':>3} {'score':>6} {'solved':>6} {'broken':>6}  group")
    for t, r in s["per_task"].items():
        print(f"{t:28} {r['n']:3d} {r['score']:+6.2f} {r['solved']:6.2f} {r['broken']:6.2f}  {r['group'] or ''}")
    print(f"overall: score {s['score']:+.3f} (95% CI {s['score_ci95'][0]:+.3f}..{s['score_ci95'][1]:+.3f}), "
          f"solved {s['solved']:.2f}, improved {s['improved']:.2f}, broken {s['broken']:.2f}, errors {s['errors']:.2f}")
    for g, r in s["by_group"].items():
        print(f"  {g:18} score {r['score']:+.3f}  solved {r['solved']:.2f}  broken {r['broken']:.2f}  ({len(r['tasks'])} tasks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
