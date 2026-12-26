#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
SERVER="$ROOT/vendor/llama.cpp/build/bin/llama-server"
MODEL="$ROOT/models/aethron.gguf"
if [[ ! -x "$SERVER" || ! -s "$MODEL" ]]; then
  echo "AETHRON runtime or model is missing. Run ./scripts/setup_linux.sh first."
  exit 1
fi
if [[ ! -d .venv ]]; then
  echo "Python environment missing. Run ./scripts/setup_linux.sh first."
  exit 1
fi
source .venv/bin/activate
mkdir -p logs data
model_ready() {
  curl -fsS http://127.0.0.1:8080/health >/dev/null 2>&1 &&
  curl -fsS http://127.0.0.1:8080/v1/models | grep -Eq '"id"[[:space:]]*:[[:space:]]*"aethron"'
}
if model_ready; then
  echo "AETHRON inference service is already online."
elif curl -fsS http://127.0.0.1:8080/health >/dev/null 2>&1; then
  echo "Port 8080 is occupied by a different inference service. Stop it and retry."
  exit 1
else
  TOTAL_KB="$(awk '/MemTotal:/ {print $2}' /proc/meminfo)"
  SWAP_KB="$(awk '/SwapTotal:/ {print $2}' /proc/meminfo)"
  echo "Detected RAM: $((TOTAL_KB / 1024)) MiB; swap: $((SWAP_KB / 1024)) MiB"
  if (( TOTAL_KB < 9500000 && SWAP_KB < 4194304 )); then
    echo "WARNING: low-memory system with less than 4 GiB swap."
    echo "On native Linux: sudo ./scripts/enable_swap.sh"
    echo "On WSL2: use scripts/configure_wsl_8gb.ps1 and run wsl --shutdown."
  fi
  "$SERVER" --model "$MODEL" --alias aethron \
    --ctx-size "${AETHRON_CTX_SIZE:-512}" \
    --batch-size "${AETHRON_BATCH_SIZE:-64}" \
    --ubatch-size "${AETHRON_UBATCH_SIZE:-32}" \
    --parallel 1 --threads "${AETHRON_THREADS:-4}" \
    --threads-batch "${AETHRON_THREADS:-4}" --gpu-layers 0 \
    --jinja --reasoning-format deepseek --temp 1.0 --top-p 0.95 \
    --top-k 20 --min-p 0 --presence-penalty 1.5 \
    --host 127.0.0.1 --port 8080 > logs/inference.log 2>&1 &
  echo $! > logs/inference.pid
  ready=0
  for _ in $(seq 1 300); do
    if model_ready; then ready=1; break; fi
    if ! kill -0 "$(cat logs/inference.pid)" 2>/dev/null; then break; fi
    sleep 2
  done
  if [[ "$ready" -ne 1 ]]; then
    echo "Inference service failed to become ready. Inspect logs/inference.log."
    exit 1
  fi
fi
echo "AETHRON is available at http://127.0.0.1:5000"
python -m backend.app
