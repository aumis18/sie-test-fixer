#!/usr/bin/env bash
# Live Serverless + chat run. Keys come from the environment only.
# SIE_BASE_URL is unset so sie-sdk uses https://api.superlinked.com
# and Authorization: Bearer "$SIE_API_KEY".
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -z "${SIE_API_KEY:-}" ]]; then
  echo "SIE_API_KEY is not set in the environment" >&2
  exit 2
fi
if [[ -z "${XAVA_API_KEY:-}" ]]; then
  echo "XAVA_API_KEY is not set in the environment" >&2
  exit 2
fi

if [[ -x "$ROOT/.venv/bin/sie-fixer" ]]; then
  export PATH="$ROOT/.venv/bin:$PATH"
fi

unset LLM_API_KEY
# shellcheck source=live_env.sh
source "$ROOT/scripts/live_env.sh"
export LLM_BASE_URL="${LLM_BASE_URL:-https://xavainf.com/v1}"
export LLM_MODEL="${LLM_MODEL:-openai/gpt-5-nano}"
export SIE_FIXER_SPEND_CAP_USD="${SIE_FIXER_SPEND_CAP_USD:-1}"
export SIE_FIXER_MAX_LLM_CALLS="${SIE_FIXER_MAX_LLM_CALLS:-12}"
export SIE_FIXER_MAX_COMPLETION_TOKENS="${SIE_FIXER_MAX_COMPLETION_TOKENS:-2500}"
export SIE_FIXER_REASONING_EFFORT="${SIE_FIXER_REASONING_EFFORT:-low}"
export SIE_FIXER_RESULTS_DIR="$ROOT/results/live"

mkdir -p "$SIE_FIXER_RESULTS_DIR"

redact_results() {
  python - << 'PY'
import os
from pathlib import Path

from sie_fixer.redact import redact

root = Path(os.environ["SIE_FIXER_RESULTS_DIR"])
suffixes = {".json", ".jsonl", ".txt", ".log", ".md"}
for path in root.rglob("*"):
    if not path.is_file() or path.suffix.lower() not in suffixes:
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    cleaned = redact(text)
    if cleaned != text:
        path.write_text(cleaned, encoding="utf-8")
PY
}
trap redact_results EXIT

LOG="$SIE_FIXER_RESULTS_DIR/console.log"
: > "$LOG"

run() {
  "$@" 2>&1 | tee -a "$LOG"
}

if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
else
  PY="python3"
fi
# Optional: SIE_FIXER_SKIP_WARMUP=1 skips the first-load calls.
if [[ "${SIE_FIXER_SKIP_WARMUP:-}" != "1" ]]; then
  run "$PY" -m sie_fixer warmup
fi
run sie-fixer doctor
run sie-fixer eval
run sie-fixer run --case all
echo "wrote $SIE_FIXER_RESULTS_DIR"
