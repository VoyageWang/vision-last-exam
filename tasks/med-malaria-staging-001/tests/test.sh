#!/bin/bash
set -euo pipefail
mkdir -p /logs/verifier
python3 /tests/evaluate.py
score=$(< /logs/verifier/reward.txt)
printf '{"reward": %s}\n' "$score" > /logs/verifier/report.json
