#!/usr/bin/env bash
# Start a vLLM server for a model directory, then the fdem API in front of it.
# Usage: MODEL_DIR=/path/to/fdem-9b ./serve_vllm.sh   (API on http://127.0.0.1:8000)
set -euo pipefail

: "${MODEL_DIR:?Set MODEL_DIR to the model directory}"
API_PORT=${API_PORT:-8000}
VLLM_PORT=${VLLM_PORT:-8091}
API_HOST=${API_HOST:-127.0.0.1}

# --prefix-match-unit 64 and --enable-mamba-shared-prefix-checkpoint save recurrent state at the end of a shared prompt prefix so fdem's priming request (sent once per field list) can be reused.
# --enable-prompt-tokens-details lets the API report cached tokens; the MTP setting speeds up generation.
export VLLM_USE_FLASHINFER_SAMPLER=0
vllm serve "$MODEL_DIR" --host 127.0.0.1 --port "$VLLM_PORT" --dtype bfloat16 --max-model-len 16384 \
  --max-num-seqs 32 --gpu-memory-utilization 0.90 --limit-mm-per-prompt '{"image":1,"video":0}' \
  --chat-template-content-format openai --generation-config vllm --enable-prefix-caching \
  --prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint \
  --enable-prompt-tokens-details --speculative-config '{"method":"mtp","num_speculative_tokens":3}' &
vllm_pid=$!
trap 'kill "$vllm_pid" 2>/dev/null || true; wait "$vllm_pid" 2>/dev/null || true' EXIT INT TERM

ready=0
for _ in {1..600}; do
  curl --silent --fail --max-time 2 "http://127.0.0.1:$VLLM_PORT/v1/models" >/dev/null && { ready=1; break; }
  kill -0 "$vllm_pid" 2>/dev/null || { echo "vLLM exited before it became ready" >&2; exit 1; }
  sleep 1
done
[ "$ready" = 1 ] || { echo "vLLM not ready after 600 s" >&2; exit 1; }

fdem-serve --backend vllm --model "$MODEL_DIR" --vllm-url "http://127.0.0.1:$VLLM_PORT" --host "$API_HOST" --port "$API_PORT"
