#!/usr/bin/env python3
"""
Build results/README.md (and the GRPO training-curve figure) from raw outputs only:

  results/refactor_bench/<label>-{greedy,sampled}/rb_summary.json   Refactor Bench (eval/summarize_rb.py)
  results/benchmarks/evalplus/<label>/{humaneval,mbpp}.log          EvalPlus pass@1
  results/benchmarks/aider_polyglot/<label>.txt                     Aider stats
  results/benchmarks/swebench_mini/<label>/*.<label>.json           SWE-bench harness report
  results/training/grpo/grpo_rounds.jsonl                           GRPO curve (training tasks)
  results/teacher/<run>/summary.json                                teacher data (if present)

  uv run --with matplotlib python scripts/make_report.py [--labels base distilled grpo]
"""

from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path

RES = Path(__file__).resolve().parents[1] / "results"
NAMES = {"base": "Qwen3.5-9B", "distilled": "+ distillation", "grpo": "+ distillation + GRPO"}
NOTES = [
    "Refactor Bench: the 10 `refactor-data/eval` tasks, never trained on, run under pi 1.5.2 in each task's "
    "Harbor container. Score per episode: 0 = submitting the untouched repo, 1 = the reference solution, "
    "−1 = behaviour broken (a file does not compile, the suite cannot run, fewer tests pass, or tests/ edited); "
    "an episode that crashed scores 0. Score = mean over tasks, 95% CI from a task-and-episode bootstrap.",
    "Task groups come from applying each reference solution one change at a time "
    "(`scripts/reward_granularity.py`): *dense* tasks reward every correct fix, *all-or-nothing* tasks "
    "pay nothing until the whole refactor is consistent (renames, splits).",
    "All models are served by `eval/serve.sh` (MLX 4-bit, thinking off) and every harness requests "
    "`default_model`, so the LoRA adapter applies.",
    "EvalPlus tests run in a Linux container (`benchmarks/Dockerfile.evalplus`): on macOS its sandbox "
    "reports every sample as a timeout.",
    "Aider polyglot: Python subset (34 exercises), whole-file edit format, 2 tries, max 4096 tokens per reply.",
    "SWE-bench Verified mini: first 20 of 50 instances (x86 images under emulation), mini-swe-agent "
    "text-based mode, 40-step limit.",
]


def load(p: Path):
    return json.loads(p.read_text()) if p.is_file() else None


def evalplus(label: str) -> dict:
    out = {}
    for ds in ("humaneval", "mbpp"):
        p = RES / "benchmarks" / "evalplus" / label / f"{ds}.log"
        if p.is_file():
            vals = re.findall(r"pass@1:\s*([0-9.]+)", p.read_text())
            if len(vals) >= 2:
                out[ds], out[ds + "+"] = float(vals[0]), float(vals[1])
    return out


def aider(label: str) -> str | None:
    p = RES / "benchmarks" / "aider_polyglot" / f"{label}.txt"
    if not p.is_file():
        return None
    t = p.read_text()
    rate, n = re.search(r"pass_rate_2:\s*([0-9.]+)", t), re.search(r"test_cases:\s*(\d+)", t)
    return f"{round(float(rate.group(1)) * int(n.group(1)) / 100)} / {n.group(1)}" if rate and n else None


def swebench(label: str) -> str | None:
    for p in glob.glob(str(RES / "benchmarks" / "swebench_mini" / label / f"*.{label}.json")):
        d = load(Path(p))
        if isinstance(d, dict) and "resolved_instances" in d:
            return f"{d['resolved_instances']} / {d['submitted_instances']}"
    return None


def rb(label: str, run: str) -> dict | None:
    return load(RES / "refactor_bench" / f"{label}-{run}" / "rb_summary.json")


def num(x, pct=False, signed=False):
    if x is None:
        return "—"
    return f"{100 * x:.1f}" if pct else (f"{x:+.3f}" if signed else f"{x:.3f}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", nargs="*", default=["base", "distilled", "grpo"])
    labels = [lb for lb in ap.parse_args().labels if rb(lb, "greedy") or rb(lb, "sampled") or evalplus(lb)]
    if not labels:
        raise SystemExit("no results yet")
    head = ["| | " + " | ".join(NAMES.get(lb, lb) for lb in labels) + " |",
            "|---|" + "---|" * len(labels)]
    rows: list[str] = []

    def row(name, fn):
        rows.append(f"| {name} | " + " | ".join(fn(lb) for lb in labels) + " |")

    sm = {lb: rb(lb, "sampled") for lb in labels}
    gr = {lb: rb(lb, "greedy") for lb in labels}
    n_s = next((s["episodes"] // max(1, s["tasks"]) for s in sm.values() if s), "K")
    row(f"**Refactor Bench score** ({n_s} episodes/task, T=0.7)",
        lambda lb: (f"**{num(sm[lb]['score'], signed=True)}** [{num(sm[lb]['score_ci95'][0], signed=True)}, "
                    f"{num(sm[lb]['score_ci95'][1], signed=True)}]") if sm[lb] else "—")
    for g in ("dense", "partial", "all-or-nothing", "unseen categories"):
        row(f"— {g} tasks", lambda lb, g=g: num(((sm[lb] or {}).get("by_group", {}).get(g) or {}).get("score"),
                                                  signed=True))
    row("Refactor Bench score (greedy, 1 episode/task)", lambda lb: num(gr[lb] and gr[lb]["score"], signed=True))
    row("improved the code % (score > 0)", lambda lb: num(sm[lb] and sm[lb]["improved"], True))
    row("solved % (score ≥ 0.8)", lambda lb: num(sm[lb] and sm[lb]["solved"], True))
    row("broke behaviour % (score = −1)", lambda lb: num(sm[lb] and sm[lb]["broken"], True))
    row("crashed episodes %", lambda lb: num(sm[lb] and sm[lb]["errors"], True))
    ep = {lb: evalplus(lb) for lb in labels}
    for key, name in (("humaneval", "HumanEval"), ("humaneval+", "HumanEval+"), ("mbpp", "MBPP"), ("mbpp+", "MBPP+")):
        row(f"{name} pass@1 %", lambda lb, k=key: num(ep[lb].get(k), True))
    row("Aider polyglot Python (2 tries)", lambda lb: aider(lb) or "—")
    row("SWE-bench Verified mini (first 20)", lambda lb: swebench(lb) or "—")

    per_task = ["", "## Refactor Bench per task (mean score, sampled)", "",
                "| task | group | " + " | ".join(NAMES.get(lb, lb) for lb in labels) + " |",
                "|---|---|" + "---|" * len(labels)]
    tasks = sorted({t for s in sm.values() if s for t in s["per_task"]})
    for t in tasks:
        grp = next((s["per_task"][t].get("group") for s in sm.values() if s and t in s["per_task"]), None)
        per_task.append(f"| `{t}` | {grp or ''} | " + " | ".join(
            num((sm[lb] or {}).get("per_task", {}).get(t, {}).get("score"), signed=True) for lb in labels) + " |")

    curve: list[str] = []
    rounds_f = RES / "training" / "grpo" / "grpo_rounds.jsonl"
    rounds = [json.loads(l) for l in rounds_f.open()] if rounds_f.is_file() else []
    if rounds:
        curve = ["", "## GRPO (training tasks; each round's rollouts come from the policy it starts with)", "",
                 "| round | train reward | broken episodes | groups with signal | teacher-guided | truncated |",
                 "|---|---|---|---|---|---|"]
        curve += [f"| {r['round']} | {num(r['train_reward'], signed=True)} | {r['broken']}/{r['episodes']} | "
                  f"{r.get('groups_used')} | {r.get('groups_guided')} | {r.get('truncated')} |" for r in rounds]
        try:
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(4.5, 3))
            ax.plot([r["round"] for r in rounds], [r["train_reward"] for r in rounds], marker="o")
            ax.axhline(0, color="grey", lw=0.8)
            ax.set_xlabel("GRPO round")
            ax.set_ylabel("train reward (0 = no-op)")
            ax.grid(alpha=0.3)
            (RES / "figures").mkdir(exist_ok=True)
            fig.tight_layout()
            fig.savefig(RES / "figures" / "grpo_curve.png", dpi=150)
            curve += ["", "![GRPO curve](figures/grpo_curve.png)"]
        except ImportError:
            pass

    teacher = []
    for p in sorted(RES.glob("teacher/*/summary.json")):
        if "smoke" in p.parent.name:
            continue
        o = load(p)["overall"]
        teacher.append(f"* `{p.parent.name}`: {o['episodes']} episodes, mean reward {num(o['mean_reward'], signed=True)}, "
                       f"{o['usable']} usable for distillation, {o['broken']} broken, ${o['cost_usd']:.2f}")
    if teacher:
        teacher = ["", "## Teacher data (training tasks)", "", *teacher]

    text = "\n".join(["# Results", "", "Generated by `scripts/make_report.py` from the raw outputs in this folder.",
                      "", *head, *rows, *per_task, *curve, *teacher, "", "## Notes", "",
                      *[f"* {n}" for n in NOTES], ""])
    (RES / "README.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
