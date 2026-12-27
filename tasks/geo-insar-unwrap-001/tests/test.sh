#!/usr/bin/env bash
set -eu
here="$(cd -- "$(dirname -- "$0")" && pwd)"
logs="${VLE_LOG_DIR:-/logs/verifier}"
mkdir -p "$logs"
printf '0\n' > "$logs/reward.txt"
printf '{"reward":0,"failures":["grader unavailable"]}\n' > "$logs/report.json"
"${VLE_PYTHON:-python3}" -I "$here/evaluate.py" "${VLE_WORKSPACE_DIR:-/workspace}" "$logs" || exit 0
