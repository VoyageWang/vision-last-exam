#!/usr/bin/env bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
log="${VLE_LOG_DIR:-/logs/verifier}"
mkdir -p "$log"
exec python3 -I "$here/evaluate.py" --gt "$here/gt.json" \
  --pred "${VLE_WORKSPACE_DIR:-/workspace}/answer.json" \
  --reward "$log/reward.txt" --report "$log/report.json"
