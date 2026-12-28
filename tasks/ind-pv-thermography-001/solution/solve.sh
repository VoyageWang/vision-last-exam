#!/usr/bin/env bash
set -eu
exec "${VLE_PYTHON:-python3}" -I "$(dirname "$0")/reference_solver.py"
