"""Produce a blind negative control. Score separately with tests/test.sh."""

import argparse
import json
import runpy
from pathlib import Path

import cv2

MODES = {
    "single-correlation": {"single": True, "correlation": True},
    "correlation": {"correlation": True},
    "single-tracking": {"single_tracking": True},
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("solver", type=Path)
    parser.add_argument("assets", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    solve = runpy.run_path(str(args.solver))["solve"]
    answer = solve(args.assets, **MODES[args.mode])
    args.destination.mkdir(exist_ok=True, parents=True)
    (args.destination / "answer.json").write_text(json.dumps(answer, indent=2) + "\n")
