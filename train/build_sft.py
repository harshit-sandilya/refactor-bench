#!/usr/bin/env python3
"""
Teacher episodes → distillation data (rejection-sampling fine-tuning: only
environment-verified episodes are learned from).

Input: trajectories.jsonl from train/generate_teacher.py (pi sessions converted
by train/pi_sessions.py). An episode is kept if the run finished without error,
did not break behaviour, scored at least --min-reward (0 = no-op, 1 = reference)
and is one linear conversation (pi did not compact or branch it).

Output (--out): train.jsonl / valid.jsonl, one episode per line:
  {"messages": [...], "tools": [...], "task", "reward", "source": "teacher"|"replay"}
train/sft.py renders each with the student's chat template and learns every
assistant turn (episodes.py). Validation holds out whole training tasks
(--valid-tasks), so validation loss measures transfer to unseen codebases.
--replay mixes in general-coding examples (train/build_replay.py) as
--replay-frac of the mix, against forgetting.

  python train/build_sft.py results/teacher/sonnet-pi/trajectories.jsonl \
      --replay train/data/replay/all.jsonl --out train/data/distill
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

VALID_TASKS = "lint-playlist-manager,guard-cinema-seating,dup-warehouse-stock"


def keep(ep: dict, min_reward: float) -> str | None:
    """Reason to drop the episode, or None to keep it."""
    s = ep.get("stats") or {}
    if ep.get("error"):
        return "error"
    if not ep.get("messages"):
        return "no conversation"
    if ep.get("reward") is None:
        return "not graded"
    if ep.get("broken"):
        return "broken"
    if ep["reward"] < min_reward:
        return "low reward"
    if s.get("compacted") or s.get("branched"):
        return "not linear"
    if not any(m["role"] == "assistant" and (m.get("tool_calls") or m.get("content"))
               for m in ep["messages"]):
        return "no assistant output"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("trajectories", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--min-reward", type=float, default=0.1)
    ap.add_argument("--max-per-task", type=int, default=12, help="cap episodes per task (best first)")
    ap.add_argument("--valid-tasks", default=VALID_TASKS)
    ap.add_argument("--replay", type=Path)
    ap.add_argument("--replay-frac", type=float, default=0.25)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    valid_tasks = {t for t in args.valid_tasks.split(",") if t}

    by_task: dict[str, list[dict]] = defaultdict(list)
    dropped: dict[str, int] = defaultdict(int)
    n_in = 0
    for path in args.trajectories:
        for line in path.open():
            if not line.strip():
                continue
            ep = json.loads(line)
            n_in += 1
            if ep.get("split", "train") != "train":
                dropped["not a training task"] += 1
                continue
            why = keep(ep, args.min_reward)
            if why:
                dropped[why] += 1
                continue
            by_task[ep["task"]].append(ep)

    data: dict[str, list[dict]] = {"train": [], "valid": []}
    per_task = {}
    for task, eps in sorted(by_task.items()):
        eps.sort(key=lambda e: -e["reward"])
        eps = eps[: args.max_per_task]
        split = "valid" if task in valid_tasks else "train"
        for e in eps:
            data[split].append({"messages": e["messages"], "tools": e["tools"], "task": task,
                                "reward": e["reward"], "source": "teacher"})
        per_task[task] = {"split": split, "episodes": len(eps),
                          "mean_reward": round(statistics.fmean(e["reward"] for e in eps), 3)}

    n_replay = {"train": 0, "valid": 0}
    if args.replay:
        rows = [json.loads(l) for l in args.replay.open() if l.strip()]
        rng.shuffle(rows)
        n_valid = max(1, len(rows) // 10)
        pools = {"valid": rows[:n_valid], "train": rows[n_valid:]}
        for split in data:
            want = round(len(data[split]) * args.replay_frac / max(1e-9, 1 - args.replay_frac))
            for r in pools[split][:want]:
                data[split].append({"messages": r["messages"], "tools": None, "task": None,
                                    "reward": None, "source": "replay"})
                n_replay[split] += 1

    args.out.mkdir(parents=True, exist_ok=True)
    for split, rows in data.items():
        rng.shuffle(rows)
        with (args.out / f"{split}.jsonl").open("w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    report = {"episodes_in": n_in, "dropped": dict(dropped), "valid_tasks": sorted(valid_tasks),
              "teacher": {s: sum(r["source"] == "teacher" for r in rows) for s, rows in data.items()},
              "replay": n_replay, "per_task": per_task, "args": {k: str(v) for k, v in vars(args).items()}}
    (args.out / "build_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("episodes_in", "dropped", "teacher", "replay")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
