#!/usr/bin/env bash
# The whole experiment, end to end. Resumable: every finished stage is skipped.
#
#   0. checks      docker, harbor, the two venvs, the model weights
#   1. base        full eval of Qwen3.5-9B (Refactor Bench + EvalPlus + Aider + SWE-bench mini)
#   2. replay      general-coding replay answered by the base model itself (self-distillation)
#   3. teacher     Claude (ANTHROPIC_API_KEY) solves the 25 training tasks under pi in Harbor
#   4. distill     LoRA SFT on verified teacher episodes + replay; checkpoint picked by rollouts
#                  on training tasks; stops here if no checkpoint improves any episode (gate)
#   5. eval        full eval of the distilled model
#   6. GRPO        ROUNDS rounds of rollouts on the training tasks + updates
#   7. eval        full eval of the final GRPO model
#   8. report      results/README.md
#
#   train/pipeline.sh
#   STAGES="1 2" train/pipeline.sh            # run only some stages
#
# env: MODEL, TEACHER_OUT (results/teacher/sonnet-pi),
#      TEACHER_SAMPLES (4), TEACHER_MAX_COST (60), ROUNDS (3), plus the knobs of
#      train/distill.sh, train/run_grpo.sh and eval/run_full_eval.sh.
# No stage reads an eval score to make a decision: eval tasks are only ever scored.
#
# Time on a 24 GB Mac (M5): each full eval ~10–14 h (Refactor Bench sampled 40 episodes,
# greedy 10, SWE-bench under x86 emulation), teacher ~4 h, distillation ~1 day,
# GRPO ~1 day per round. A bigger Mac can raise MAX_TOKENS / CONCURRENCY.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
export MODEL=${MODEL:-mlx-community/Qwen3.5-9B-MLX-4bit}
TEACHER_OUT=${TEACHER_OUT:-results/teacher/sonnet-pi}
export ROUNDS=${ROUNDS:-3}
STAGES=${STAGES:-"0 1 2 3 4 5 6 7 8"}
PY="uv run --project refactoring_environment python"
MLX=train/.venv-mlx/bin/python
LAST_GRPO=train/adapters/grpo-r$ROUNDS
want() { [[ " $STAGES " == *" $1 "* ]]; }
log() { echo "[pipeline $(date +%H:%M)] $*"; }
mkdir -p train/logs

if want 0; then
  command -v harbor >/dev/null || { echo "harbor CLI missing (uv tool install harbor)"; exit 1; }
  docker info >/dev/null 2>&1 || { echo "Docker is not running"; exit 1; }
  [ -x "$MLX" ] || { echo "MLX venv missing: uv venv train/.venv-mlx && uv pip install --python train/.venv-mlx mlx-lm transformers"; exit 1; }
  [ -x benchmarks/.venv/bin/evalplus.codegen ] || { echo "benchmarks venv missing (see benchmarks/*.sh)"; exit 1; }
  $MLX -c "from huggingface_hub import snapshot_download as s; s('$MODEL')" >/dev/null
  (cd refactoring_environment && uv run pytest -q -m "not slow" >/dev/null) || { echo "environment tests fail"; exit 1; }
  log "checks ok"
fi

if want 1; then
  log "base eval"; eval/run_full_eval.sh base
fi

if want 2 && [ ! -s train/data/replay/all.jsonl ]; then
  log "replay (base model answers)"
  pkill -f "eval/mlx_server.py" || true
  eval/serve.sh "$MODEL" "" 8080 > train/logs/server-replay.log 2>&1 &
  SERVER=$!
  until curl -sf http://127.0.0.1:8080/v1/models >/dev/null; do sleep 2; done
  $MLX train/build_replay.py --n 300 --out train/data/replay
  kill $SERVER; wait $SERVER 2>/dev/null || true
fi

if want 3 && [ ! -s "$TEACHER_OUT/summary.json" ]; then
  [ -n "${ANTHROPIC_API_KEY:-}" ] || { echo "stage 3 needs ANTHROPIC_API_KEY (set it, or put teacher data in $TEACHER_OUT)"; exit 1; }
  log "teacher trajectories"
  $PY train/generate_teacher.py --out "$TEACHER_OUT" --samples "${TEACHER_SAMPLES:-4}" \
      --max-cost "${TEACHER_MAX_COST:-60}"
fi
unset ANTHROPIC_API_KEY  # nothing after stage 3 talks to Anthropic

if want 4 && [ ! -f train/adapters/distill/adapters.safetensors ]; then
  log "distillation"; train/distill.sh "$TEACHER_OUT/trajectories.jsonl"
fi

if want 5; then log "distilled eval"; eval/run_full_eval.sh distilled train/adapters/distill; fi

if want 6 && [ ! -f "$LAST_GRPO/adapters.safetensors" ]; then
  log "GRPO"; INIT_ADAPTER=train/adapters/distill GUIDE="$TEACHER_OUT/trajectories.jsonl" train/run_grpo.sh
fi

if want 7; then log "GRPO eval"; eval/run_full_eval.sh grpo "$LAST_GRPO"; fi

if want 8; then uv run --with matplotlib python scripts/make_report.py; fi
log "pipeline done"
