#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${VLE_LOG_DIR:-/logs/verifier}"
mkdir -p "$LOG_DIR"
"${VLE_PYTHON:-python3}" "$SCRIPT_DIR/evaluate.py"
score=$(< "$LOG_DIR/reward.txt")
printf '{"reward": %s}\n' "$score" > "$LOG_DIR/report.json"
