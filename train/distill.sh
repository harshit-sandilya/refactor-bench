#!/usr/bin/env bash
# Distillation: teacher episodes (train/generate_teacher.py) → LoRA on Qwen3.5-9B.
#
#   train/distill.sh results/teacher/sonnet-pi/trajectories.jsonl [more.jsonl ...]
#
#   1. train/build_sft.py     keep verified episodes (not broken, reward ≥ MIN_REWARD),
#                             hold out VALID_TASKS, mix in REPLAY_FRAC general-coding replay
#   2. train/sft.py           whole-episode LoRA SFT on every assistant turn, checkpoints
#                             every EVAL_EVERY steps (24 GB Mac: episodes ≤ MAX_TOKENS)
#   3. train/select_checkpoint.py   pick the checkpoint by rollouts on training tasks;
#                             exits 1 (gate) if none improves any episode
#
# env: MODEL, OUT (train/adapters/distill), DATA (train/data/distill), EPOCHS (2), LR (5e-5),
#      ACCUM (4), RANK (16), MAX_TOKENS (8192), MIN_REWARD (0.1), REPLAY
#      (train/data/replay/all.jsonl; regenerate it with the student: train/build_replay.py),
#      REPLAY_FRAC (0.25), EVAL_EVERY (25), SELECT (1; 0 skips step 3)
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
[ $# -ge 1 ] || { echo "usage: train/distill.sh <trajectories.jsonl> [...]"; exit 1; }
MODEL=${MODEL:-mlx-community/Qwen3.5-9B-MLX-4bit}
OUT=${OUT:-train/adapters/distill}
DATA=${DATA:-train/data/distill}
REPLAY=${REPLAY:-train/data/replay/all.jsonl}
MLX=train/.venv-mlx/bin/python
mkdir -p train/logs

RARGS=()
if [ -n "$REPLAY" ] && [ -f "$REPLAY" ]; then RARGS=(--replay "$REPLAY" --replay-frac "${REPLAY_FRAC:-0.25}")
else echo "[distill] WARNING: no replay data at '$REPLAY' (train/build_replay.py): training without it"; fi
$MLX train/build_sft.py "$@" --out "$DATA" --min-reward "${MIN_REWARD:-0.1}" ${RARGS[@]+"${RARGS[@]}"}
$MLX train/sft.py --data "$DATA" --out "$OUT" --model "$MODEL" --epochs "${EPOCHS:-2}" \
    --lr "${LR:-5e-5}" --accum "${ACCUM:-4}" --rank "${RANK:-16}" --max-tokens "${MAX_TOKENS:-8192}" \
    --eval-every "${EVAL_EVERY:-25}" 2>&1 | tee train/logs/sft-distill.log
if [ "${SELECT:-1}" = "1" ]; then
  uv run --project refactoring_environment python train/select_checkpoint.py "$OUT" --model "$MODEL"
fi
echo "distillation done → $OUT"
