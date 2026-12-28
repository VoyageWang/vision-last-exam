"""Deterministic offline scorer for the interception gate."""

import argparse
from decimal import Decimal, DecimalException, localcontext
import json
import os
from pathlib import Path
import stat

LIMIT = 65536
RULES = {
    "Y_mm": (Decimal("20"), "depth_order"),
    "Z_mm": (Decimal("15"), "height_order"),
    "t_hit_ms": (Decimal("6"), "arrival_order"),
}


def exact_object(pairs):
    obj = {}
    for key, value in pairs:
        if key != key.strip() or key in obj:
            raise ValueError("duplicate or padded key")
        obj[key] = value
    return obj


def reject_constant(token):
    raise ValueError("nonfinite number")


def number(text):
    if len(text) > 128 or abs(int(text.lower().partition("e")[2] or "0")) > 1000:
        raise ValueError("number outside syntax limits")
    return Decimal(text)


def load(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as src:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("not a regular file")
        data = src.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("oversized file")
    return json.loads(
        data.decode("utf-8"),
        object_pairs_hook=exact_object,
        parse_int=number,
        parse_float=number,
        parse_constant=reject_constant,
    )


def grade(answer, truth):
    if not isinstance(answer, dict) or answer.keys() != truth.keys():
        return {"error": "invalid top-level keys"}
    rows = answer["throws"]
    if not isinstance(rows, dict) or rows.keys() != truth["throws"].keys():
        return {"error": "invalid throw IDs"}
    details = {}
    for name, reference in truth["throws"].items():
        row = rows[name]
        if (
            not isinstance(row, dict)
            or row.keys() != RULES.keys()
            or not all(isinstance(x, Decimal) and x.is_finite() for x in row.values())
        ):
            details[name] = {"pass": False, "error": "expected three finite numbers"}
            continue
        # Keep even the lowest allowed decimal place. No binary floats or epsilon.
        errors = {k: abs(row[k] - reference[k]) for k in RULES}
        details[name] = {
            "pass": all(errors[k] <= tol for k, (tol, _) in RULES.items()),
            "absolute_error": {k: str(v) for k, v in errors.items()},
        }
    orders = {}
    for field, (_, key) in RULES.items():
        order = answer[key]
        orders[key] = (
            order == truth[key]
            and all("error" not in d for d in details.values())
            and all(rows[a][field] < rows[b][field] for a, b in zip(order, order[1:]))
        )
    return {
        "throws": details,
        "orders": orders,
        "pass": all(orders.values()) and all(d["pass"] for d in details.values()),
    }


def main():
    parser = argparse.ArgumentParser()
    for field in ("gt", "pred", "reward", "report"):
        parser.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    truth = load(args.gt)
    try:
        with localcontext() as ctx:
            ctx.prec = 2300
            report = grade(load(args.pred), truth)
    except (
        OSError,
        ValueError,
        TypeError,
        ArithmeticError,
        DecimalException,
        RecursionError,
    ):
        report = {"error": "missing, unreadable or malformed answer"}
    report["reward"] = int(report.get("pass", False))
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    args.reward.write_text(str(report["reward"]) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
