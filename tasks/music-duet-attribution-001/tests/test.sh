#!/usr/bin/env bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
logs="${VLE_LOG_DIR:-/logs/verifier}"
mkdir -p "$logs"
"${VLE_PYTHON:-python3}" -I "$here/evaluate.py" --gt "$here/gt.json" \
    --pred "${VLE_WORKSPACE_DIR:-/workspace}/answer.json" \
    --reward "$logs/reward.txt" --report "$logs/report.json"
