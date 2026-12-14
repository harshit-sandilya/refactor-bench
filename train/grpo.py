#!/usr/bin/env python3
"""
One GRPO update on environment-verified rewards (RLVR), whole multi-turn pi
episodes, MLX + LoRA on Qwen3.5.

Input: rollouts.jsonl from train/rollouts.py (K episodes per training task,
sampled from the current policy = --init-adapter). Reward = the task reward
(0 = no-op, 1 = reference, −1 = behaviour broken), verified by the shared grader.

  advantage   A_i = R_i − mean_g R   per task group (Dr. GRPO, arXiv:2503.20783:
              no division by the group std); groups without reward spread are skipped
  guidance    (--guide teacher trajectories) a group whose best rollout scores
              below --guide-below gets --guide-k verified teacher episodes of that
              task as extra members (off-policy, cf. LUFFY arXiv:2504.14945); their
              "old" log-probs are the current policy's, so they start at ratio 1
  tokens      every assistant token of an episode (train/episodes.py), one forward
              pass per episode; all of an episode's tokens share its advantage
  objective   token-level PPO-clip on the ratio to the rollout policy + β·KL (k3)
              to it, summed over tokens and divided by a constant (Dr. GRPO), so
              long episodes are not down-weighted per token
  update      LoRA only, --epochs passes, --accum episodes per optimizer step

Memory on a 24 GB Mac: like train/sft.py (episodes capped at --max-tokens; their
later turns are dropped and counted).

References: GRPO (arXiv:2402.03300), Dr. GRPO (arXiv:2503.20783), RLVR as in
Tülu 3 (arXiv:2411.15124) and DeepSeek-R1 (arXiv:2501.12948).

  python train/grpo.py results/training/grpo-r1/rollouts.jsonl \
      --init-adapter train/adapters/distill --out train/adapters/grpo-r1
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_map

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_sft import keep as usable_teacher  # noqa: E402
from episodes import tokenize_episode  # noqa: E402
from mlx_utils import load_policy, save_adapter, token_logprobs  # noqa: E402

DEFAULT_MODEL = "mlx-community/Qwen3.5-9B-MLX-4bit"


def load_jsonl(paths: list[Path]) -> list[dict]:
    return [json.loads(l) for p in paths for l in p.open() if l.strip()]


def group_advantages(rollouts: list[dict], guides: dict[str, list[dict]], args, rng) -> tuple[list, dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for e in rollouts:
        groups[e["task"]].append(e)
    scored, st = [], {"groups": len(groups), "used": 0, "guided": 0, "flat": 0, "rewards": []}
    for task, g in sorted(groups.items()):
        rs = [e["reward"] for e in g]
        st["rewards"] += rs
        if guides.get(task) and max(rs) < args.guide_below:
            g = g + rng.sample(guides[task], min(args.guide_k, len(guides[task])))
            st["guided"] += 1
        rs = [e["reward"] for e in g]
        if len(g) < 2 or statistics.pstdev(rs) < args.min_std:
            st["flat"] += 1
            continue
        st["used"] += 1
        mu = statistics.fmean(rs)
        scored += [(e, r - mu) for e, r in zip(g, rs) if abs(r - mu) > 1e-6]
    return scored, st


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rollouts", nargs="+", type=Path)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--init-adapter", help="LoRA of the rollout policy (omit = fresh LoRA on the base)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=float, default=32.0)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--clip", type=float, default=0.2)
    ap.add_argument("--beta", type=float, default=0.02, help="KL weight")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--accum", type=int, default=4, help="episodes per optimizer step")
    ap.add_argument("--norm-tokens", type=float, default=4096.0, help="Dr. GRPO loss divisor")
    ap.add_argument("--max-tokens", type=int, default=8192, help="24 GB Mac; raise on bigger machines")
    ap.add_argument("--min-std", type=float, default=0.02)
    ap.add_argument("--guide", nargs="*", type=Path, default=[], help="teacher trajectories.jsonl")
    ap.add_argument("--guide-k", type=int, default=2)
    ap.add_argument("--guide-below", type=float, default=0.1)
    ap.add_argument("--guide-min-reward", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    t0 = time.time()

    rollouts = [e for e in load_jsonl(args.rollouts)
                if e.get("split") == "train" and not e.get("error") and e.get("reward") is not None
                and e.get("messages")]
    guides: dict[str, list[dict]] = defaultdict(list)
    for e in load_jsonl(args.guide):
        if usable_teacher(e, args.guide_min_reward) is None and e.get("split", "train") == "train":
            guides[e["task"]].append(e | {"_guide": True})
    scored, gst = group_advantages(rollouts, guides, args, rng)
    print(f"[grpo] {len(rollouts)} rollouts, {gst['groups']} task groups: {gst['used']} with reward "
          f"spread ({gst['guided']} teacher-guided), {gst['flat']} flat", flush=True)

    args.out.mkdir(parents=True, exist_ok=True)
    lora = {"rank": args.rank, "scale": args.alpha / args.rank, "dropout": 0.0}
    model, tok, cfg = load_policy(args.model, args.init_adapter, -1, lora, train=True)
    samples, truncated = [], 0
    for ep, adv in scored:
        t = tokenize_episode(tok, ep, args.max_tokens)
        truncated += t.truncated
        pos = [i for i, m in enumerate(t.mask) if m and i > 0]
        if pos:
            samples.append({"ids": mx.array(t.ids), "pos": mx.array(pos), "adv": adv,
                            "guide": bool(ep.get("_guide")), "task": ep["task"]})
    report = {"rollouts": len(rollouts), **{k: v for k, v in gst.items() if k != "rewards"},
              "reward_mean": statistics.fmean(gst["rewards"]) if gst["rewards"] else None,
              "samples": len(samples), "truncated": truncated, "steps": [],
              "args": {k: str(v) for k, v in vars(args).items()}}
    if not samples:
        print("[grpo] no learning signal: adapter unchanged")
        if args.init_adapter:
            for f in ("adapters.safetensors", "adapter_config.json"):
                shutil.copy(Path(args.init_adapter) / f, args.out / f)
        else:
            save_adapter(model, cfg, args.out)
        (args.out / "grpo_report.json").write_text(json.dumps(report, indent=2))
        return 0

    # log-probs of the rollout policy (before any update)
    for s in samples:
        s["old"] = mx.stop_gradient(token_logprobs(model, s["ids"], s["pos"]))
        mx.eval(s["old"])

    def loss_fn(model, ids, pos, old, adv):
        lp = token_logprobs(model, ids, pos)
        ratio = mx.exp(lp - old)
        pg = -mx.minimum(ratio * adv, mx.clip(ratio, 1 - args.clip, 1 + args.clip) * adv)
        d = old - lp
        kl = mx.exp(d) - d - 1                      # k3 estimator of KL(π || π_old)
        loss = (pg + args.beta * kl).sum() / args.norm_tokens
        return loss, (kl.mean(), (mx.abs(ratio - 1) > args.clip).astype(mx.float32).mean())

    vg = nn.value_and_grad(model, loss_fn)
    opt = optim.Adam(learning_rate=args.lr)
    step = 0
    for epoch in range(args.epochs):
        rng.shuffle(samples)
        for i in range(0, len(samples), args.accum):
            batch = samples[i:i + args.accum]
            acc, losses, kls, clips = None, [], [], []
            for s in batch:
                (loss, (kl, clipf)), grads = vg(model, s["ids"], s["pos"], s["old"], mx.array(s["adv"]))
                acc = grads if acc is None else tree_map(mx.add, acc, grads)
                mx.eval(acc, loss, kl, clipf)
                losses.append(loss.item()); kls.append(kl.item()); clips.append(clipf.item())
            opt.update(model, tree_map(lambda g: g / len(batch), acc))
            mx.eval(model.trainable_parameters(), opt.state)
            step += 1
            row = {"epoch": epoch, "step": step, "loss": statistics.fmean(losses), "kl": statistics.fmean(kls),
                   "clip_frac": statistics.fmean(clips), "min": round((time.time() - t0) / 60, 1),
                   "peak_gb": round(mx.get_peak_memory() / 2**30, 2)}
            report["steps"].append(row)
            print(f"[grpo] {json.dumps(row)}", flush=True)

    save_adapter(model, cfg, args.out)
    report["minutes"] = round((time.time() - t0) / 60, 1)
    (args.out / "grpo_report.json").write_text(json.dumps(report, indent=2))
    print(f"[grpo] saved → {args.out} ({report['minutes']} min)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
