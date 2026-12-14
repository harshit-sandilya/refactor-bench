#!/usr/bin/env bash
# GRPO on the environment's verifiable reward (RLVR), ROUNDS rounds of:
#   1. rollouts: the current policy solves every training task SAMPLES times under
#      pi in Harbor (train/rollouts.py; eval tasks are never used)
#   2. update:   train/grpo.py on those episodes (Dr. GRPO advantages, PPO-clip + KL,
#      optional teacher-guided groups from GUIDE)
#   3. curve:    the round's train reward → results/training/grpo_rounds.jsonl
#
#   train/run_grpo.sh                         # rounds 1..ROUNDS, resumable
# env: MODEL, INIT_ADAPTER (default train/adapters/distill), ROUNDS (3), SAMPLES (4), TEMP (1.0),
#      CONCURRENCY (2), LR (1e-5), BETA (0.02), MAX_TOKENS (8192), GUIDE (teacher trajectories,
#      empty = no guidance), OUT (results/training/grpo), ADAPTERS (train/adapters)
#
# 24 GB Mac: rollouts take ~5–15 min per episode at 2 at a time, the update
# ~2–5 min per episode per epoch (train/mlx_utils.py). One round of 25 tasks × 4
# samples is roughly a day; SAMPLES=2 or a task subset (TASKS) halves it.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
MODEL=${MODEL:-mlx-community/Qwen3.5-9B-MLX-4bit}
INIT_ADAPTER=${INIT_ADAPTER:-train/adapters/distill}
ROUNDS=${ROUNDS:-3}
SAMPLES=${SAMPLES:-4}
TEMP=${TEMP:-1.0}
CONCURRENCY=${CONCURRENCY:-2}
LR=${LR:-1e-5}
BETA=${BETA:-0.02}
MAX_TOKENS=${MAX_TOKENS:-8192}
GUIDE=${GUIDE:-}
TASKS=${TASKS:-}
OUT=${OUT:-results/training/grpo}
ADAPTERS=${ADAPTERS:-train/adapters}
PY="uv run --project refactoring_environment python"
MLX=train/.venv-mlx/bin/python
mkdir -p "$OUT" "$ADAPTERS" train/logs

PREV=$INIT_ADAPTER
for R in $(seq 1 "$ROUNDS"); do
  NEXT=$ADAPTERS/grpo-r$R
  if [ -f "$NEXT/adapters.safetensors" ]; then PREV=$NEXT; continue; fi
  RUN=$OUT/r$R
  $PY train/rollouts.py --out "$RUN" --adapter "$PREV" --model "$MODEL" --split train \
      --samples "$SAMPLES" --temp "$TEMP" --concurrency "$CONCURRENCY" ${TASKS:+--tasks $TASKS}
  $MLX train/grpo.py "$RUN/rollouts.jsonl" --model "$MODEL" --init-adapter "$PREV" --out "$NEXT" \
      --lr "$LR" --beta "$BETA" --max-tokens "$MAX_TOKENS" ${GUIDE:+--guide $GUIDE} \
      2>&1 | tee "train/logs/grpo-r$R.log"
  python3 - "$R" "$RUN/summary.json" "$NEXT/grpo_report.json" >> "$OUT/grpo_rounds.jsonl" <<'PY'
import json, sys
s, g = json.load(open(sys.argv[2]))["overall"], json.load(open(sys.argv[3]))
print(json.dumps({"round": int(sys.argv[1]), "train_reward": s["mean_reward"], "broken": s["broken"],
                  "episodes": s["episodes"], "groups_used": g.get("used"), "groups_guided": g.get("guided"),
                  "truncated": g.get("truncated")}))
PY
  PREV=$NEXT
done
echo "GRPO done → $PREV"
