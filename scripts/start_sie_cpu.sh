#!/usr/bin/env bash
# Self-hosted SIE on CPU. Models load on first use; --preload fetches them at startup.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ ! -x .venv/bin/sie-server ]]; then
  echo "missing .venv/bin/sie-server. Install with: pip install 'sie-server[local]==0.11.6'" >&2
  exit 1
fi
mkdir -p .sie
export SIE_DEVICE=cpu
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export TOKENIZERS_PARALLELISM=false
export HF_HUB_DISABLE_TELEMETRY=1
MODELS="sentence-transformers/all-MiniLM-L6-v2,cross-encoder/ms-marco-MiniLM-L-6-v2,urchade/gliner_multi-v2.1"
echo "starting sie-server on 127.0.0.1:8091 device=cpu models=${MODELS}"
exec .venv/bin/sie-server serve \
  --host 127.0.0.1 \
  --port 8091 \
  --device cpu \
  --models "$MODELS" \
  --preload "$MODELS" \
  --log-level info
