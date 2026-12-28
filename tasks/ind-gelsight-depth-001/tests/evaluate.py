"""Offline binary verifier. No participant number is converted to float."""

import argparse
import json
import os
import stat
from decimal import Decimal
from pathlib import Path

LIMIT = 65536
TOL = {"x_mm": Decimal("0.22"), "y_mm": Decimal("0.22")}


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k.strip() != k or k in result:
            raise ValueError("duplicate or padded key")
        result[k] = v
    return result


def constant(_):
    raise ValueError("non-finite constant")


def number(token):
    exponent = token.lower().partition("e")[2]
    if exponent and abs(int(exponent.lstrip("+-").lstrip("0") or "0")) > 999:
        raise ValueError("unsupported exponent")
    return Decimal(token)


def submission(path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("not a regular file")
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("too large")
    return json.loads(
        raw.decode("utf-8"),
        parse_int=number,
        parse_float=number,
        parse_constant=constant,
        object_pairs_hook=unique,
    )


def grade(gt, pred):
    root = pred if isinstance(pred, dict) else {}
    probes = root.get("probes")
    if not isinstance(probes, dict):
        probes = {}
    schema = root.keys() == gt.keys() and probes.keys() == gt["probes"].keys()
    order = root.get("x_order")
    expected = gt["x_order"]
    rank_valid = (
        isinstance(order, list)
        and len(order) == len(expected)
        and all(isinstance(s, str) for s in order)
        and set(order) == set(expected)
    )
    rank_ok = rank_valid and order == expected
    details = {}
    for key, target in gt["probes"].items():
        row = probes.get(key)
        if not isinstance(row, dict) or row.keys() != TOL.keys():
            details[key] = {"ok": False, "error": "missing or unexpected fields"}
            schema = False
            continue
        result = {}
        for axis, tol in TOL.items():
            value = row[axis]
            if not isinstance(value, Decimal) or not value.is_finite():
                result[axis] = "not a finite number"
                schema = False
            else:
                # Only do arithmetic on short trusted values. A difference
                # involving a long input could round back onto the boundary.
                center = target[axis]
                result[axis] = (
                    "low"
                    if value < center - tol
                    else "high"
                    if value > center + tol
                    else "ok"
                )
        details[key] = {"ok": all(s == "ok" for s in result.values()), "axes": result}
    passed = sum(r["ok"] for r in details.values())
    return {
        "reward": int(schema and rank_ok and passed == len(details)),
        "schema_ok": schema and rank_valid,
        "ranking_ok": rank_ok,
        "samples_passed": passed,
        "samples": details,
    }


def main():
    parser = argparse.ArgumentParser()
    for name in ("gt", "pred", "reward", "report"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    gt = json.loads(
        args.gt.read_text(),
        parse_int=Decimal,
        parse_float=Decimal,
        object_pairs_hook=unique,
        parse_constant=constant,
    )
    try:
        pred = submission(args.pred)
    except (OSError, ValueError, ArithmeticError, RecursionError, TypeError) as exc:
        report = grade(gt, None)
        report["error"] = "missing or invalid submission: " + type(exc).__name__
    else:
        report = grade(gt, pred)
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    args.reward.write_text(str(report["reward"]) + "\n")
    print(
        f"samples={report['samples_passed']}/{len(gt['probes'])} order={report['ranking_ok']} reward={report['reward']}"
    )


if __name__ == "__main__":
    main()
