#!/usr/bin/env bash
# Serve the student (optionally + LoRA adapter) on an OpenAI-compatible endpoint
# for pi (Harbor rollouts / evaluation) and the benchmark harnesses.
#
#   eval/serve.sh <model> [adapter-dir] [port]
#   env: TEMP (default sampling temperature when a request sets none; 0 = greedy),
#        HOST (default 127.0.0.1; Docker Desktop reaches it as host.docker.internal)
#
# * eval/mlx_server.py = mlx_lm.server + tolerant tool-argument decoding + keep-alives.
# * Thinking off (enable_thinking=false): the generation prompt ends in an empty
#   <think></think>, exactly the format the training code renders (train/episodes.py).
# * Clients must request model "default_model": mlx_lm only applies --adapter-path to
#   that name (any other name silently serves the base model).
# * Concurrency 2: a 24 GB Mac runs out of Metal memory with more long agent contexts.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
MODEL=${1:?model}
ADAPTER=${2:-}
PORT=${3:-8080}
ARGS=()
[ -n "$ADAPTER" ] && ARGS=(--adapter-path "$ADAPTER")
exec "$ROOT/train/.venv-mlx/bin/python" "$ROOT/eval/mlx_server.py" --model "$MODEL" ${ARGS[@]+"${ARGS[@]}"} \
  --host "${HOST:-127.0.0.1}" --port "$PORT" --temp "${TEMP:-0.0}" \
  --chat-template-args '{"enable_thinking": false}' \
  --decode-concurrency 2 --prompt-concurrency 1 --prompt-cache-bytes 2000000000
