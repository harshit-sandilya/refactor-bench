#!/usr/bin/env python3
"""
Student rollouts: serve the model (+ LoRA adapter) locally and let it solve tasks
under pi in Harbor, exactly like evaluation. Used for GRPO collection, checkpoint
selection and the Refactor Bench evaluation.

  python train/rollouts.py --model mlx-community/Qwen3.5-9B-MLX-4bit \
      --adapter train/adapters/distill --split train --samples 4 --temp 1.0 \
      --out results/training/grpo-r1

  1. eval/serve.sh (mlx_lm server + tool-argument fix + keep-alives, thinking off,
     default sampling temperature --temp; requests use model "default_model" so the
     adapter applies)
  2. per task: harbor run -p <task> -a harbor_pi:RefactorPi -m openai/default_model
       --ak model_api=openai-completions --ak version=1.5.2 --ak thinking=off
       --ak max_turns=<scenario max_steps>, reaching the server through
       OPENAI_BASE_URL=http://host.docker.internal:<port>/v1
  3. stop the server; every trial → rollouts.jsonl (train/pi_sessions.py format +
     task, split, policy, reward, broken, grade) and summary.json

Resumable like train/generate_teacher.py (finished tasks are skipped).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "train"))
sys.path.insert(0, str(ROOT))

from generate_teacher import PI_VERSION, collect, finished_trials, summarise  # noqa: E402
from refactoring_environment.tasks import Registry  # noqa: E402

DEFAULT_MODEL = "mlx-community/Qwen3.5-9B-MLX-4bit"


def start_server(model: str, adapter: str | None, port: int, temp: float, log: Path) -> subprocess.Popen:
    env = {**os.environ, "TEMP": str(temp)}
    cmd = [str(ROOT / "eval" / "serve.sh"), model, adapter or "", str(port)]
    log.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, env=env, stdout=log.open("w"), stderr=subprocess.STDOUT,
                            start_new_session=True)
    url = f"http://127.0.0.1:{port}/v1/models"
    for _ in range(600):
        if proc.poll() is not None:
            raise SystemExit(f"model server exited (see {log})")
        try:
            urllib.request.urlopen(url, timeout=2)
            return proc
        except OSError:
            time.sleep(2)
    raise SystemExit("model server did not come up in 20 min")


def stop_server(proc: subprocess.Popen | None) -> None:
    if proc and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)


def run_task(task, args, out: Path) -> int:
    cmd = ["harbor", "run", "-p", str(task.dir), "-a", "harbor_pi:RefactorPi",
           "-m", "openai/default_model", "--ak", "model_api=openai-completions",
           "--ak", f"version={args.pi_version}", "--ak", "thinking=off",
           "--ak", f"max_turns={task.scenario.max_steps}",
           "-k", str(args.samples), "-n", str(args.concurrency),
           "-o", str(out / "harbor"), "--job-name", task.name]
    env = {**os.environ,
           "PYTHONPATH": os.pathsep.join([str(ROOT / "eval"), os.environ.get("PYTHONPATH", "")]),
           "OPENAI_BASE_URL": f"http://host.docker.internal:{args.port}/v1",
           "OPENAI_API_KEY": "local",  # placeholder: the local server ignores it
           "REFACTOR_PI_MAX_TOKENS": str(args.max_reply_tokens),
           "REFACTOR_PI_CONTEXT": str(args.context)}
    env.pop("ANTHROPIC_API_KEY", None)  # never sent to student runs
    log = out / "logs" / f"{task.name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    print(f"[rollouts] {task.name}: {args.samples} × policy={args.adapter or 'base'}, "
          f"{task.scenario.max_steps} turns", flush=True)
    with log.open("w") as fh:
        return subprocess.run(cmd, env=env, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--adapter", default=None, help="LoRA adapter dir (omit for the base model)")
    ap.add_argument("--split", default="train", choices=["train", "eval"])
    ap.add_argument("--tasks", nargs="*")
    ap.add_argument("--samples", type=int, default=4)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--temp", type=float, default=1.0, help="sampling temperature (0 = greedy)")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--max-reply-tokens", type=int, default=8192)
    ap.add_argument("--context", type=int, default=32768)
    ap.add_argument("--pi-version", default=PI_VERSION)
    ap.add_argument("--convert-only", action="store_true")
    args = ap.parse_args()

    out = args.out.resolve()
    (out / "harbor").mkdir(parents=True, exist_ok=True)
    reg = Registry()
    names = args.tasks or reg.names(args.split)
    if any(reg.task(n).split != args.split for n in names):
        raise SystemExit(f"--tasks must all be {args.split} tasks")
    todo = [n for n in names if len(finished_trials(out / "harbor" / n)) < args.samples]
    if todo and not args.convert_only:
        if shutil.which("harbor") is None:
            raise SystemExit("harbor CLI not found")
        (out / "config.json").write_text(json.dumps({k: (str(v) if isinstance(v, Path) else v)
                                                     for k, v in vars(args).items()} | {"tasks": names}, indent=2))
        server = start_server(args.model, args.adapter, args.port, args.temp, out / "logs" / "server.log")
        try:
            for name in todo:
                job = out / "harbor" / name
                if job.exists():
                    stale = out / "harbor" / "_incomplete" / f"{name}-{int(time.time())}"
                    stale.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(job), stale)
                rc = run_task(reg.task(name), args, out)
                if rc != 0:
                    print(f"[rollouts] {name}: harbor exited {rc}")
        finally:
            stop_server(server)

    policy = args.adapter or "base"
    eps = collect(out, policy, args.split)
    with (out / "rollouts.jsonl").open("w") as fh:
        for e in eps:
            e.pop("teacher", None)
            e.update({"policy": policy, "model": args.model, "temp": args.temp})
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    summary = summarise(eps, 0.1)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    o = summary["overall"]
    print(f"[rollouts] {o['episodes']} episodes, mean reward {o['mean_reward']}, {o['broken']} broken, "
          f"{o['errors']} errors → {out / 'rollouts.jsonl'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
