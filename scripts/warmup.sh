#!/usr/bin/env bash
# One tiny call per configured SIE model. Keys stay in the environment.
# Sources the same Serverless model ids as run_live.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck source=live_env.sh
source "$ROOT/scripts/live_env.sh"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  exec "$ROOT/.venv/bin/python" -m sie_fixer warmup "$@"
fi
exec python3 -m sie_fixer warmup "$@"
