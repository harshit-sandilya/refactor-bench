#!/usr/bin/env bash
# HumanEval+ and MBPP+ (EvalPlus), greedy pass@1.
#  1. generate on the host against an OpenAI-compatible endpoint (mlx_lm.server)
#  2. execute tests in a Linux container — EvalPlus's sandboxed runner reports
#     every sample as a timeout on macOS, so host-side evaluation is unusable.
#
# Usage: benchmarks/run_evalplus.sh <run-name> [port]
set -euo pipefail
NAME=${1:?usage: run_evalplus.sh <run-name> [port]}
PORT=${2:-8080}
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$HERE/../results/benchmarks/evalplus/$NAME"
mkdir -p "$OUT"
export OPENAI_API_KEY=${OPENAI_API_KEY:-no-key}
docker image inspect refactor-bench-evalplus >/dev/null 2>&1 || docker build -t refactor-bench-evalplus -f "$HERE/Dockerfile.evalplus" "$HERE"
for DS in humaneval mbpp; do
  "$HERE/.venv/bin/evalplus.codegen" --model default_model --dataset "$DS" \
    --backend openai --base-url "http://127.0.0.1:${PORT}/v1" --greedy \
    --root "$OUT" 2>&1 | tail -2
  rm -f "$OUT/$DS/"*_eval_results.json
  docker run --rm -v "$OUT:/w" refactor-bench-evalplus evalplus.evaluate --dataset "$DS" \
    --samples "/w/$DS/default_model_openai_temp_0.0.jsonl" --parallel 4 2>&1 \
    | tee "$OUT/${DS}.log" | grep -A1 -E "^${DS}"
done
