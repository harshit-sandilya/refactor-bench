#!/usr/bin/env python3
"""
General-coding replay data, mixed into distillation so the student keeps its
general coding skill (HumanEval/MBPP dropped ~6 points with refactor-only SFT).

Prompts: Magicoder OSS-Instruct-75K (Wei et al. 2023, arXiv:2312.02120), the
authors' decontaminated release, Python only; we additionally drop any prompt
sharing a 10-word sequence with HumanEval+ or MBPP+.
Answers: the *base* student's own greedy answers (self-distillation replay,
Yang et al. 2024, arXiv:2402.13669) — training on them keeps the model close to
its original distribution instead of teaching it a new one. They must come from
the student being trained (now Qwen3.5-9B, thinking off as served): replay
answered by another model would teach that model's outputs.

  eval/serve.sh mlx-community/Qwen3.5-9B-MLX-4bit &          # base model, no adapter
  train/.venv-mlx/bin/python train/build_replay.py --n 300 --out train/data/replay
"""

from __future__ import annotations

import argparse
import json
import random
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SRC = Path("train/data/_src/magicoder/data-oss_instruct-decontaminated.jsonl")
BENCH = [Path.home() / "Library/Caches/evalplus/HumanEvalPlus-v0.1.10.jsonl",
         Path.home() / "Library/Caches/evalplus/MbppPlus-v0.2.0.jsonl"]


def ngrams(text: str, n: int = 10) -> set[tuple[str, ...]]:
    w = re.findall(r"\w+", text.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def bench_ngrams() -> set:
    grams: set = set()
    for p in BENCH:
        if p.is_file():
            for line in p.open():
                row = json.loads(line)
                grams |= ngrams(row.get("prompt", "") + " " + row.get("canonical_solution", ""))
    if not grams:
        raise SystemExit("EvalPlus data not found; run benchmarks/run_evalplus.sh once first")
    return grams


def answer(base_url: str, prompt: str) -> str:
    body = json.dumps({"model": "default_model", "temperature": 0.0, "max_tokens": 1536,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(f"{base_url}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=600))["choices"][0]
    return "" if out["finish_reason"] == "length" else out["message"]["content"].strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--out", type=Path, default=Path("train/data/replay"))
    ap.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    bench = bench_ngrams()
    rows = [json.loads(l) for l in SRC.open()]
    pool = [r["problem"] for r in rows
            if r.get("lang") == "python" and 200 < len(r["problem"]) < 2500]
    random.Random(args.seed).shuffle(pool)
    picked, dropped = [], 0
    for p in pool:
        if ngrams(p) & bench:
            dropped += 1
            continue
        picked.append(p)
        if len(picked) >= int(args.n * 1.2):  # margin for truncated answers
            break

    with ThreadPoolExecutor(2) as ex:
        answers = list(ex.map(lambda p: answer(args.base_url, p), picked))
    examples = [{"messages": [{"role": "user", "content": p}, {"role": "assistant", "content": a}]}
                for p, a in zip(picked, answers) if a][: args.n]

    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "all.jsonl", "w") as f:
        for ex_ in examples:
            f.write(json.dumps(ex_) + "\n")
    report = {"examples": len(examples), "python_pool": len(pool),
              "dropped_benchmark_overlap": dropped, "truncated": sum(not a for a in answers)}
    (args.out / "report.json").write_text(json.dumps(report, indent=2))
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
