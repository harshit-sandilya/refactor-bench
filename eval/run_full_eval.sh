#!/usr/bin/env bash
# Full evaluation of one model (+ optional LoRA adapter). Results land under results/ by LABEL.
#
#   Refactor Bench   the 10 refactor-data/eval tasks, pi 1.5.2 in Harbor (train/rollouts.py
#                    --split eval): greedy (1 episode per task) and sampled (T=0.7, K per task)
#                    → results/refactor_bench/<label>-{greedy,sampled}/rb_summary.json
#   EvalPlus         HumanEval+ / MBPP+, greedy pass@1    → results/benchmarks/evalplus/<label>/
#   Aider polyglot   34 Python exercises, whole-file edits, 2 tries → results/benchmarks/aider_polyglot/
#   SWE-bench        Verified mini, first 20 instances, mini-swe-agent → results/benchmarks/swebench_mini/
#
#   eval/run_full_eval.sh <label> [adapter-dir]
#   e.g. eval/run_full_eval.sh base
#        eval/run_full_eval.sh distilled train/adapters/distill
#
# env: MODEL (mlx-community/Qwen3.5-9B-MLX-4bit), K (4 sampled episodes per task), PORT (8080),
#      SKIP_RB=1 / SKIP_SAMPLED=1 / SKIP_BENCH=1, SWE_SLICE (0:20), CONCURRENCY (2)
# Every finished part is skipped on rerun. The model is served with thinking off
# (eval/serve.sh); every harness asks for "default_model" so the adapter applies.
set -euo pipefail
LABEL=${1:?usage: eval/run_full_eval.sh <label> [adapter-dir]}
ADAPTER=${2:-}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
MODEL=${MODEL:-mlx-community/Qwen3.5-9B-MLX-4bit}
K=${K:-4}
PORT=${PORT:-8080}
CONCURRENCY=${CONCURRENCY:-2}
PY="uv run --project refactoring_environment python"
export PYTHONWARNINGS=ignore
[ -z "$ADAPTER" ] || [ -f "$ADAPTER/adapters.safetensors" ] || { echo "no adapter at $ADAPTER"; exit 1; }
docker info >/dev/null 2>&1 || { open -a Docker; until docker info >/dev/null 2>&1; do sleep 5; done; }
pkill -f "eval/mlx_server.py" || true

if [ -z "${SKIP_RB:-}" ]; then
  RUNS=("greedy 1 0.0"); [ -z "${SKIP_SAMPLED:-}" ] && RUNS+=("sampled $K 0.7")
  for run in "${RUNS[@]}"; do
    set -- $run
    OUT=results/refactor_bench/$LABEL-$1
    [ -f "$OUT/rb_summary.json" ] && continue
    $PY train/rollouts.py --out "$OUT" --model "$MODEL" ${ADAPTER:+--adapter "$ADAPTER"} \
        --split eval --samples "$2" --temp "$3" --concurrency "$CONCURRENCY" --port "$PORT"
    python3 eval/summarize_rb.py "$OUT"
  done
fi

if [ -z "${SKIP_BENCH:-}" ]; then
  mkdir -p train/logs
  TEMP=0.0 eval/serve.sh "$MODEL" "$ADAPTER" "$PORT" > "train/logs/server-bench-$LABEL.log" 2>&1 &
  SERVER=$!
  trap 'kill $SERVER 2>/dev/null || true' EXIT
  until curl -sf "http://127.0.0.1:$PORT/v1/models" >/dev/null; do
    kill -0 $SERVER 2>/dev/null || { echo "server died (train/logs/server-bench-$LABEL.log)"; exit 1; }
    sleep 2
  done
  [ -s "results/benchmarks/evalplus/$LABEL/mbpp.log" ] || benchmarks/run_evalplus.sh "$LABEL" "$PORT"
  [ -s "results/benchmarks/aider_polyglot/$LABEL.txt" ] || benchmarks/run_aider_polyglot.sh "$LABEL" "$PORT"
  # done = the swebench harness report (<model>.<run_id>.json), not preds.json
  ls results/benchmarks/swebench_mini/"$LABEL"/*."$LABEL".json >/dev/null 2>&1 \
    || SLICE=${SWE_SLICE:-0:20} benchmarks/run_swebench_mini.sh "$LABEL" "$PORT"
fi
echo "full eval done: $LABEL"
