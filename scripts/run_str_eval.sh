#!/usr/bin/env bash
# Standalone STR eval for an 8 GB laptop (ADR-043). Quit VS Code and the Ollama app first.
# Starts its own Ollama server (one request, one model; the server reads these env vars,
# not the client), runs the resumable eval, then unloads the model and stops the server.
# Interrupted? Run it again: finished cases are restored from outputs/str/checkpoints/.
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
export OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1
PORT=11435  # not 11434, so it never clashes with the Ollama app
mkdir -p outputs/str
OLLAMA_HOST="127.0.0.1:$PORT" ollama serve >outputs/str/ollama_serve.log 2>&1 &
SERVER=$!
cleanup() {
  OLLAMA_HOST="127.0.0.1:$PORT" ollama stop aml-student-typology2 >/dev/null 2>&1 || true
  kill "$SERVER" 2>/dev/null || true
}
trap cleanup EXIT
until curl -sf "http://127.0.0.1:$PORT/api/version" >/dev/null; do
  kill -0 "$SERVER" 2>/dev/null || { echo "ollama serve failed; see outputs/str/ollama_serve.log" >&2; exit 1; }
  sleep 1
done
OLLAMA_HOST="http://127.0.0.1:$PORT" python -m mule_sop.reporting.str_eval
