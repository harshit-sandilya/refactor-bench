#!/usr/bin/env python3
"""
Distillation: LoRA fine-tuning of Qwen3.5 on whole teacher episodes (MLX).

Each example (train/build_sft.py) is rendered with the student's chat template
and the tool schemas pi sent; every assistant turn is learned in one forward
pass (train/episodes.py), the rest of the conversation is context. Loss = mean
negative log-likelihood over the assistant tokens of a group of --accum
episodes (token-weighted, so long episodes count by their length).

Memory on a 24 GB Mac (Qwen3.5-9B 4-bit + LoRA r16, train/mlx_utils.py):
8k tokens peak ~17.5 GB; --max-tokens 10240 keeps the first 10k tokens of an
episode and trains its complete turns only.

LR: linear warmup then cosine decay to 10%. Every --eval-every steps: mean
validation NLL per token and a checkpoint (adapters/<step>/); the checkpoint
used downstream is picked by rollouts on the training tasks
(train/select_checkpoint.py), not by validation loss.

  python train/sft.py --data train/data/distill --out train/adapters/distill \
      --model mlx-community/Qwen3.5-9B-MLX-4bit --epochs 2
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_map

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episodes import tokenize_episode  # noqa: E402
from mlx_utils import load_policy, save_adapter, token_logprobs  # noqa: E402

DEFAULT_MODEL = "mlx-community/Qwen3.5-9B-MLX-4bit"


def load_split(path: Path, tok, max_tokens: int) -> tuple[list[dict], dict]:
    items, stats = [], {"examples": 0, "truncated": 0, "turns_dropped": 0, "no_target": 0, "tokens": 0}
    for line in path.open() if path.is_file() else []:
        ep = json.loads(line)
        t = tokenize_episode(tok, ep, max_tokens)
        stats["examples"] += 1
        stats["truncated"] += t.truncated
        stats["turns_dropped"] += t.turns_total - t.turns
        n = sum(t.mask)
        if n == 0:
            stats["no_target"] += 1
            continue
        stats["tokens"] += len(t.ids)
        pos = [i for i, m in enumerate(t.mask) if m and i > 0]
        items.append({"ids": t.ids, "pos": pos, "n": len(pos), "source": ep.get("source"), "task": ep.get("task")})
    return items, stats


def lr_at(step: int, total: int, lr: float, warmup: int) -> float:
    if step < warmup:
        return lr * (step + 1) / warmup
    p = (step - warmup) / max(1, total - warmup)
    return lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * min(1.0, p))))


def evaluate(model, items: list[dict]) -> float | None:
    if not items:
        return None
    tot, n = 0.0, 0
    for it in items:
        lp = token_logprobs(model, mx.array(it["ids"]), mx.array(it["pos"]))
        tot += -lp.sum().item()
        n += it["n"]
    return tot / n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True, help="dir with train.jsonl / valid.jsonl")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--init-adapter", help="continue from an existing LoRA adapter")
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=float, default=32.0, help="LoRA scale = alpha / rank")
    ap.add_argument("--num-layers", type=int, default=-1, help="LoRA on the last N blocks (-1 = all)")
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--max-steps", type=int, default=0, help="stop after N optimizer steps (0 = epochs)")
    ap.add_argument("--accum", type=int, default=4, help="episodes per optimizer step")
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--warmup", type=float, default=0.1, help="fraction of steps")
    ap.add_argument("--max-tokens", type=int, default=8192, help="24 GB Mac; raise on bigger machines")
    ap.add_argument("--grad-clip", type=float, default=1.0)
    ap.add_argument("--eval-every", type=int, default=25, help="optimizer steps between eval + checkpoint")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    random.seed(args.seed)
    mx.random.seed(args.seed)
    t0 = time.time()

    lora = {"rank": args.rank, "scale": args.alpha / args.rank, "dropout": 0.0}
    model, tok, cfg = load_policy(args.model, args.init_adapter, args.num_layers, lora, train=True)
    train, tstats = load_split(args.data / "train.jsonl", tok, args.max_tokens)
    valid, vstats = load_split(args.data / "valid.jsonl", tok, args.max_tokens)
    if not train:
        raise SystemExit("no training examples")
    steps = args.max_steps or max(1, math.ceil(len(train) * args.epochs / args.accum))
    warmup = max(1, int(steps * args.warmup))
    print(f"[sft] {len(train)} train / {len(valid)} valid episodes, {tstats['tokens']} train tokens, "
          f"{tstats['truncated']} truncated ({tstats['turns_dropped']} turns dropped); {steps} steps",
          flush=True)

    opt = optim.AdamW(learning_rate=args.lr, weight_decay=0.0)

    def loss_fn(model, ids, pos, denom):
        return -token_logprobs(model, ids, pos).sum() / denom

    value_and_grad = nn.value_and_grad(model, loss_fn)
    args.out.mkdir(parents=True, exist_ok=True)
    log = (args.out / "log.jsonl").open("a")
    order: list[dict] = []
    history = []
    for step in range(steps):
        group = []
        for _ in range(args.accum):
            if not order:
                order = train[:]
                random.shuffle(order)
            group.append(order.pop())
        denom = float(sum(it["n"] for it in group))
        acc, total = None, 0.0
        for it in group:
            loss, grads = value_and_grad(model, mx.array(it["ids"]), mx.array(it["pos"]), mx.array(denom))
            acc = grads if acc is None else tree_map(mx.add, acc, grads)
            mx.eval(acc, loss)
            total += loss.item()
        if args.grad_clip > 0:
            acc, gnorm = optim.clip_grad_norm(acc, args.grad_clip)
        else:
            gnorm = mx.array(0.0)
        opt.learning_rate = lr_at(step, steps, args.lr, warmup)
        opt.update(model, acc)
        mx.eval(model.trainable_parameters(), opt.state)
        row = {"step": step + 1, "loss": round(total, 4), "lr": opt.learning_rate.item() if hasattr(opt.learning_rate, "item") else opt.learning_rate,
               "grad_norm": round(gnorm.item(), 3), "tokens": int(denom), "min": round((time.time() - t0) / 60, 1),
               "peak_gb": round(mx.get_peak_memory() / 2**30, 2)}
        if (step + 1) % args.eval_every == 0 or step + 1 == steps:
            row["val_nll"] = evaluate(model, valid)
            save_adapter(model, cfg, args.out / f"{step + 1:06d}")
            history.append((step + 1, row["val_nll"]))
        print(f"[sft] {json.dumps(row)}", flush=True)
        log.write(json.dumps(row) + "\n")
        log.flush()
    save_adapter(model, cfg, args.out)  # last step = default adapter; select_checkpoint may replace it
    (args.out / "sft_report.json").write_text(json.dumps(
        {"train": tstats, "valid": vstats, "steps": steps, "checkpoints": history,
         "minutes": round((time.time() - t0) / 60, 1), "args": {k: str(v) for k, v in vars(args).items()}},
        indent=2))
    print(f"[sft] done → {args.out} ({(time.time() - t0) / 60:.1f} min)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
