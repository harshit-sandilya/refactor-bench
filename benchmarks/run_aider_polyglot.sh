#!/usr/bin/env bash
# Aider polyglot benchmark, Python subset (34 Exercism exercises), whole-file
# edit format, 2 tries. Model code runs inside Docker; the model is served on
# the host by mlx_lm.server.
#
# Usage: benchmarks/run_aider_polyglot.sh <run-name> [port]
set -euo pipefail
NAME=${1:?usage: run_aider_polyglot.sh <run-name> [port]}
PORT=${2:-8080}
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
[ -d vendor/aider ] || git clone --depth 1 https://github.com/Aider-AI/aider.git vendor/aider
mkdir -p vendor/tmp.benchmarks
[ -d vendor/tmp.benchmarks/polyglot-benchmark ] || \
  git clone --depth 1 https://github.com/Aider-AI/polyglot-benchmark.git vendor/tmp.benchmarks/polyglot-benchmark
docker build -q -t refactor-bench-aider -f Dockerfile.aider . >/dev/null
cp aider.model.settings.yml vendor/tmp.benchmarks/aider.model.settings.yml

docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  -v "$HERE/vendor/tmp.benchmarks:/benchmarks" \
  -e OPENAI_API_BASE="http://host.docker.internal:${PORT}/v1" \
  -e OPENAI_API_KEY=no-key \
  refactor-bench-aider \
  python benchmark/benchmark.py "$NAME" --new \
    --model "openai/default_model" --edit-format whole \
    --read-model-settings /benchmarks/aider.model.settings.yml \
    --languages python --tries 2 --threads 4 --exercises-dir polyglot-benchmark

# Summarise into results/
RUN_DIR=$(ls -d vendor/tmp.benchmarks/*--"$NAME" | tail -1)
mkdir -p "$HERE/../results/benchmarks/aider_polyglot"
docker run --rm -v "$HERE/vendor/tmp.benchmarks:/benchmarks" refactor-bench-aider \
  python benchmark/benchmark.py --stats "/benchmarks/$(basename "$RUN_DIR")" \
  | tee "$HERE/../results/benchmarks/aider_polyglot/${NAME}.txt"
