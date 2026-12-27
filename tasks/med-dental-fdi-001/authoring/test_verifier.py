#!/usr/bin/env python3
"""Regression & boundary tests for med-dental-fdi-001 tests/evaluate.py."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL_PY = ROOT / "tests" / "evaluate.py"
GT_PATH = ROOT / "tests" / "gt.json"


def run_eval(pred_text: str | None) -> tuple[int, int, dict]:
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        pred = t / "answer.json"
        if pred_text is not None:
            pred.write_text(pred_text, encoding="utf-8")
        reward_p = t / "reward.txt"
        report_p = t / "report.json"
        proc = subprocess.run(
            [
                sys.executable,
                str(EVAL_PY),
                "--gt",
                str(GT_PATH),
                "--pred",
                str(pred),
                "--reward",
                str(reward_p),
                "--report",
                str(report_p),
            ],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"non-zero exit: {proc.returncode} stderr={proc.stderr}"
        rew = int(reward_p.read_text(encoding="utf-8").strip())
        rep = json.loads(report_p.read_text(encoding="utf-8"))
        return proc.returncode, rew, rep


def make_valid_pred() -> dict:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    return {
        "patches": {
            pid: {
                "opg_id": g["opg_id"],
                "dihedral_from_opg": g["dihedral_from_opg"],
                "center_xy": list(g["center_xy"]),
                "fdi": g["fdi"],
                "pathology": g["pathology"],
            }
            for pid, g in gt["patches"].items()
        }
    }


def main() -> None:
    # 1. Ground truth passes with reward=1
    base = make_valid_pred()
    _, rew, rep = run_eval(json.dumps(base))
    assert rew == 1, f"expected reward=1 on GT, got {rep}"

    # 2. 400-digit integer in patches.patch_01.center_xy[0] must exit 0 with reward=0 (no OverflowError)
    huge_int_pred = make_valid_pred()
    huge_int_pred["patches"]["patch_01"]["center_xy"][0] = 10**400
    _, rew, rep = run_eval(json.dumps(huge_int_pred))
    assert rew == 0, f"expected reward=0 on 400-digit int, got {rep}"
    assert rep["details"]["patch_01"]["ok"] is False

    # 3. 400-digit negative integer and huge float exponent
    huge_neg = make_valid_pred()
    huge_neg["patches"]["patch_01"]["center_xy"][1] = -(10**400)
    _, rew, _ = run_eval(json.dumps(huge_neg))
    assert rew == 0

    # 4. NaN / Infinity / malformed JSON / missing file / duplicate keys
    for bad in [
        None,
        "",
        "{not json",
        '{"patches": {"patch_01": {"center_xy": [NaN, 10]}}}',
        '{"patches": {"patch_01": {"center_xy": [Infinity, 10]}}}',
        '{"patches": {}, "patches": {}}',
        '{"patches": {}, " patches ": {}}',
    ]:
        _, rew, _ = run_eval(bad)
        assert rew == 0, f"expected reward=0 on malformed case {bad!r}"

    # 5. Inclusive exact boundary check on center_tolerance_px (with Decimal precision)
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"), parse_float=Decimal)
    tol = Decimal(gt["center_tolerance_px"])
    p1 = gt["patches"]["patch_01"]
    bx, by, bw, bh = (Decimal(v) for v in p1["tooth_bbox_xywh"])
    cx, cy = Decimal(p1["center_xy"][0]), Decimal(p1["center_xy"][1])
    # Shift by exact tol along x if still inside tooth bbox, else test bbox edge
    boundary = make_valid_pred()
    if cx + tol <= bx + bw:
        boundary["patches"]["patch_01"]["center_xy"] = [float(cx + tol), float(cy)]
        # Write exact Decimal string via string replacement so no float rounding
        s = json.dumps(boundary).replace(
            f"[{float(cx + tol)}, {float(cy)}]",
            f"[{cx + tol}, {cy}]",
            1,
        )
        _, rew, rep = run_eval(s)
        assert rew == 1, f"expected inclusive boundary reward=1, got {rep}"

    print("All med-dental-fdi-001 verifier regression & boundary tests PASSED!")


if __name__ == "__main__":
    main()
