#!/usr/bin/env bash
set -eu
logs=${VLE_LOG_DIR:-/logs/verifier}
"${VLE_PYTHON:-python3}" -I "$(dirname "$0")/evaluate.py"
test -s "$logs/reward.txt"
test -s "$logs/report.json"
