#!/usr/bin/env bash
# SWE-bench Verified *mini* (50 instances, MariusHobbhahn/swe-bench-verified-mini)
# with mini-swe-agent (text-based bash-block actions: small local models do not
# emit native tool calls), then scored with the official swebench harness.
# Both steps use Docker; on Apple Silicon the x86 SWE-bench images run under
# emulation and are slow. Use SLICE=0:20 for a quicker partial run.
#
# Usage: benchmarks/run_swebench_mini.sh <run-name> [port]
set -euo pipefail
NAME=${1:?usage: run_swebench_mini.sh <run-name> [port]}
PORT=${2:-8080}
SLICE=${SLICE:-0:50}
STEP_LIMIT=${STEP_LIMIT:-40}
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$HERE/../results/benchmarks/swebench_mini/$NAME"
DATASET=MariusHobbhahn/swe-bench-verified-mini
mkdir -p "$OUT"
export MSWEA_COST_TRACKING=ignore_errors
# SWE-bench images are x86-only; run them under emulation on Apple Silicon.
export DOCKER_DEFAULT_PLATFORM=linux/amd64

# Pre-pull the (large, emulated) instance images: the agent's container start
# times out after 120 s, which a cold pull exceeds.
"$HERE/.venv/bin/python" - "$DATASET" "$SLICE" <<'PY' | while read -r IMG; do
import sys
from datasets import load_dataset
ds = load_dataset(sys.argv[1], split="test")
a, b = (int(x) for x in sys.argv[2].split(":"))
for row in ds.select(range(a, min(b, len(ds)))):
    iid = row["instance_id"].replace("__", "_1776_").lower()
    print(f"docker.io/swebench/sweb.eval.x86_64.{iid}:latest")
PY
  for TRY in 1 2 3 4 5; do
    docker image inspect "$IMG" >/dev/null 2>&1 && break
    docker pull -q "$IMG" </dev/null || { echo "pull failed ($TRY): $IMG"; sleep $((TRY * 20)); }
  done
done

"$HERE/.venv/bin/mini-extra" swebench \
  --subset "$DATASET" --split test --slice "$SLICE" --workers 2 \
  --model "openai/default_model" -o "$OUT" \
  -c swebench_backticks.yaml --model-class litellm_textbased \
  -c "model.model_kwargs.api_base=http://127.0.0.1:${PORT}/v1" \
  -c "model.model_kwargs.api_key=no-key" \
  -c "model.model_kwargs.temperature=0.0" \
  -c "model.cost_tracking=ignore_errors" \
  -c "agent.step_limit=${STEP_LIMIT}"

cd "$OUT"
"$HERE/.venv/bin/python" -m swebench.harness.run_evaluation \
  --dataset_name "$DATASET" --split test \
  --predictions_path "$OUT/preds.json" \
  --run_id "$NAME" --max_workers 2 --timeout 1800 2>&1 | tee "$OUT/eval.log"
