#!/usr/bin/env python3
"""
Teacher trajectories: Claude (Anthropic API) solves the training tasks under the
exact harness the student is trained and evaluated with — pi 1.5.2 inside each
task's Harbor container — and the runs are converted into chat episodes.

  export ANTHROPIC_API_KEY=...        # read by Harbor, passed into the container; never logged
  uv run --project refactoring_environment python train/generate_teacher.py \
      --out results/teacher/sonnet-pi --samples 4 --max-cost 60

Per task (refactor-data/train only; eval tasks are never touched):
  harbor run -p refactor-data/train/<task> -a harbor_pi:RefactorPi \
      -m anthropic/<model> --ak version=1.5.2 --ak thinking=off --ak max_turns=<scenario max_steps> \
      -k <samples> -n <concurrency> -o <out>/harbor --job-name <task>
The verifier grades each final /app with the shared grader (reward, broken, grade.json).

Outputs in --out:
  harbor/<task>/...         raw Harbor jobs (pi sessions, verifier output)
  trajectories.jsonl        one episode per line (train/pi_sessions.py format) plus
                            task, split, model, reward, broken, grade
  summary.json              per task: episodes, mean reward, broken rate, usable, cost

Resumable: a task whose job already has --samples finished trials is skipped; an
incomplete job is moved to harbor/_incomplete/ and rerun. --max-cost stops before
starting a new task once the spend recorded in the sessions reaches the cap.
Nothing is filtered here: train/build_sft.py decides what to learn from.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "train"))
sys.path.insert(0, str(ROOT))

import pi_sessions  # noqa: E402
from refactoring_environment.tasks import Registry  # noqa: E402

PI_VERSION = "1.5.2"
DEFAULT_MODEL = "claude-sonnet-5-5"


def finished_trials(job: Path) -> list[Path]:
    """Trials of a Harbor job that produced a verifier result or a recorded failure."""
    if not job.is_dir():
        return []
    return sorted(t for t in job.iterdir()
                  if t.is_dir() and "__" in t.name and (t / "result.json").is_file())


def run_job(task, args, out: Path) -> int:
    budget = task.scenario.max_steps
    cmd = ["harbor", "run", "-p", str(task.dir), "-a", "harbor_pi:RefactorPi",
           "-m", f"anthropic/{args.model}",
           "--ak", f"version={args.pi_version}", "--ak", f"thinking={args.thinking}",
           "--ak", f"max_turns={budget}",
           "-k", str(args.samples), "-n", str(args.concurrency),
           "-o", str(out / "harbor"), "--job-name", task.name]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT / "eval"), os.environ.get("PYTHONPATH", "")])}
    print(f"[teacher] {task.name}: {args.samples} × {args.model}, budget {budget} turns", flush=True)
    if args.dry_run:
        print("  " + " ".join(cmd))
        return 0
    log = out / "logs" / f"{task.name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w") as fh:
        return subprocess.run(cmd, env=env, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode


def collect(out: Path, model: str, split: str) -> list[dict]:
    """Every finished trial under out/harbor → episode records (rebuilt from scratch)."""
    eps = []
    for job in sorted(p for p in (out / "harbor").iterdir() if p.is_dir() and not p.name.startswith("_")):
        for i, trial in enumerate(finished_trials(job)):
            ep = pi_sessions.load_trial(trial)
            ep.update({"task": job.name, "split": split, "sample": i, "teacher": model,
                       "harness": f"pi {PI_VERSION}"})
            eps.append(ep)
    return eps


def summarise(eps: list[dict], min_reward: float) -> dict:
    by_task: dict[str, list[dict]] = {}
    for e in eps:
        by_task.setdefault(e["task"], []).append(e)
    rows = {}
    for task, es in sorted(by_task.items()):
        rewards = [e["reward"] for e in es if e["reward"] is not None]
        rows[task] = {
            "episodes": len(es),
            "errors": sum(bool(e["error"]) for e in es),
            "mean_reward": round(statistics.fmean(rewards), 3) if rewards else None,
            "broken": sum(bool(e["broken"]) for e in es),
            "usable": sum(usable(e, min_reward) for e in es),
            "cost_usd": round(sum((e.get("stats") or {}).get("cost_usd", 0.0) for e in es), 3),
        }
    allr = [e["reward"] for e in eps if e["reward"] is not None]
    return {"tasks": rows, "overall": {
        "episodes": len(eps), "mean_reward": round(statistics.fmean(allr), 3) if allr else None,
        "broken": sum(bool(e["broken"]) for e in eps), "usable": sum(usable(e, min_reward) for e in eps),
        "errors": sum(bool(e["error"]) for e in eps),
        "cost_usd": round(sum(r["cost_usd"] for r in rows.values()), 3)}}


def usable(e: dict, min_reward: float) -> bool:
    """The default distillation filter (train/build_sft.py applies its own)."""
    s = e.get("stats") or {}
    return (not e["error"] and e["reward"] is not None and not e["broken"] and e["reward"] >= min_reward
            and not s.get("compacted") and not s.get("branched"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL, help="Anthropic model id (pi's catalog)")
    ap.add_argument("--split", default="train", choices=["train"], help="teacher data never uses eval tasks")
    ap.add_argument("--tasks", nargs="*", help="subset of training tasks (default: all 25)")
    ap.add_argument("--samples", type=int, default=4, help="episodes per task")
    ap.add_argument("--concurrency", type=int, default=2, help="containers at once (Harbor -n)")
    ap.add_argument("--thinking", default="off", help="pi thinking level for the teacher (student runs off)")
    ap.add_argument("--pi-version", default=PI_VERSION)
    ap.add_argument("--max-cost", type=float, default=50.0, help="USD; no new task starts beyond it")
    ap.add_argument("--min-reward", type=float, default=0.1, help="'usable' threshold in the summary")
    ap.add_argument("--dry-run", action="store_true", help="print the Harbor commands only")
    ap.add_argument("--convert-only", action="store_true", help="rebuild trajectories.jsonl from out/harbor")
    args = ap.parse_args()

    out = args.out.resolve()
    (out / "harbor").mkdir(parents=True, exist_ok=True)
    registry = Registry()
    names = args.tasks or registry.names(args.split)
    bad = [n for n in names if registry.task(n).split != "train"]
    if bad:
        raise SystemExit(f"not training tasks: {bad}")

    if not args.convert_only:
        if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set")
        if shutil.which("harbor") is None:
            raise SystemExit("harbor CLI not found")
        (out / "config.json").write_text(json.dumps(
            {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()}
            | {"tasks": names, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}, indent=2))
        for name in names:
            task = registry.task(name)
            job = out / "harbor" / name
            if len(finished_trials(job)) >= args.samples:
                continue
            spent = summarise(collect(out, args.model, args.split), args.min_reward)["overall"]["cost_usd"]
            if spent >= args.max_cost:
                print(f"[teacher] spent ${spent:.2f} ≥ --max-cost {args.max_cost}: stopping before {name}")
                break
            if job.exists() and not args.dry_run:
                stale = out / "harbor" / "_incomplete" / f"{name}-{int(time.time())}"
                stale.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(job), stale)
            rc = run_job(task, args, out)
            if rc != 0:
                print(f"[teacher] {name}: harbor exited {rc} (see {out / 'logs' / (name + '.log')})")
        if args.dry_run:
            return 0

    eps = collect(out, args.model, args.split)
    with (out / "trajectories.jsonl").open("w") as fh:
        for e in eps:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    summary = summarise(eps, args.min_reward)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(f"{'task':28} {'n':>3} {'reward':>7} {'broken':>6} {'usable':>6} {'cost$':>7}")
    for task, r in summary["tasks"].items():
        mr = f"{r['mean_reward']:+.3f}" if r["mean_reward"] is not None else "   n/a"
        print(f"{task:28} {r['episodes']:3d} {mr:>7} {r['broken']:6d} {r['usable']:6d} {r['cost_usd']:7.2f}")
    o = summary["overall"]
    print(f"overall: {o['episodes']} episodes, mean reward {o['mean_reward']}, {o['broken']} broken, "
          f"{o['usable']} usable, {o['errors']} errors, ${o['cost_usd']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
