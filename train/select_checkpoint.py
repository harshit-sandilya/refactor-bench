#!/usr/bin/env python3
"""
Pick the distillation checkpoint by what matters: rollouts on TRAINING tasks
(never eval), ranked by mean reward, then by the share of episodes that improved
the code. Validation loss alone picked an early checkpoint in round 2 that
answered with a file view and gave up.

Also the gate before GRPO: if the best checkpoint improves no training episode,
RL has no positive signal to amplify and the script exits 1.

  python train/select_checkpoint.py train/adapters/distill --tasks ... --samples 1
  (checkpoints are the numbered sub-directories train/sft.py writes)
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("adapter_dir", type=Path)
    ap.add_argument("--checkpoints", nargs="*", help="sub-dirs to compare (default: up to 4, evenly spaced)")
    ap.add_argument("--tasks", nargs="*", help="training tasks to roll out (default: 8 spread over categories)")
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--temp", type=float, default=0.7)
    ap.add_argument("--model", default="mlx-community/Qwen3.5-9B-MLX-4bit")
    ap.add_argument("--out", type=Path, default=ROOT / "results/training/ckpt-select")
    ap.add_argument("--min-improved", type=float, default=0.05)
    args = ap.parse_args()

    ckpts = args.checkpoints or sorted(p.name for p in args.adapter_dir.iterdir()
                                       if p.is_dir() and p.name.isdigit())
    if not args.checkpoints and len(ckpts) > 4:
        ckpts = [ckpts[round(i * (len(ckpts) - 1) / 3)] for i in range(4)]
    tasks = args.tasks or ["lint-library-catalog", "deadcode-recipe-scaler", "types-event-scheduler",
                           "style-gym-membership", "guard-loan-eligibility", "dup-grade-reports",
                           "mixed-gitlog-parser", "godclass-url-shortener"]
    rows = []
    for c in ckpts:
        run = args.out / c
        subprocess.run(["uv", "run", "--project", "refactoring_environment", "python", "train/rollouts.py",
                        "--out", str(run), "--adapter", str(args.adapter_dir / c), "--model", args.model,
                        "--split", "train", "--tasks", *tasks, "--samples", str(args.samples),
                        "--temp", str(args.temp)], cwd=ROOT, check=True)
        eps = [json.loads(l) for l in (run / "rollouts.jsonl").open()]
        r = [e["reward"] if e["reward"] is not None else -1.0 for e in eps]
        rows.append({"checkpoint": c, "n": len(eps), "reward": round(statistics.fmean(r), 3),
                     "improved": round(sum(x > 0 for x in r) / len(r), 3),
                     "broken": round(sum(bool(e["broken"]) for e in eps) / len(eps), 3)})
        print(f"[select] {json.dumps(rows[-1])}", flush=True)
    best = max(rows, key=lambda x: (x["reward"], x["improved"]))
    for f in ("adapters.safetensors", "adapter_config.json"):
        shutil.copy(args.adapter_dir / best["checkpoint"] / f, args.adapter_dir / f)
    (args.adapter_dir / "selected.json").write_text(json.dumps({"selected": best, "all": rows}, indent=2))
    print(f"[select] using checkpoint {best['checkpoint']}")
    if best["improved"] < args.min_improved:
        print(f"[select] GATE FAILED: the best checkpoint improves {best['improved']:.0%} of training "
              f"episodes (< {args.min_improved:.0%}); GRPO would have no positive signal")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
