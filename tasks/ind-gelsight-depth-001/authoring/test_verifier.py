"""Black-box verifier regression tests; only the standard library is needed."""

import json
import os
import subprocess
import tempfile
from copy import deepcopy
from decimal import Decimal, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GT = json.loads((ROOT / "tests/gt.json").read_text())
VALID = json.dumps(GT)
KEY = next(iter(GT["probes"]))


def main():
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        path = work / "answer.json"

        def check(payload, expected=0):
            nonlocal count
            for name in ["answer.json", "reward.txt", "report.json"]:
                (work / name).unlink(missing_ok=True)
            if isinstance(payload, bytes):
                path.write_bytes(payload)
            elif isinstance(payload, str):
                path.write_text(payload)
            elif payload is not None:
                path.write_text(json.dumps(payload))
            proc = subprocess.run(
                ["bash", str(ROOT / "tests/test.sh")],
                env={**os.environ, "VLE_WORKSPACE_DIR": tmp, "VLE_LOG_DIR": tmp},
                capture_output=True,
                check=False,
                timeout=5,
            )
            assert proc.returncode == 0 and not proc.stderr, (count, proc.stderr)
            assert (work / "reward.txt").read_text().strip() == str(expected), count
            report = json.loads((work / "report.json").read_text())
            assert (
                report["reward"] == expected
                and report["samples"].keys() == GT["probes"].keys()
            )
            count += 1
            return report

        def token(axis, raw):
            marker = f'"{axis}": {GT["probes"][KEY][axis]}'
            return VALID.replace(marker, f'"{axis}": {raw}', 1)

        check(VALID, 1)
        check(VALID.ljust(65536), 1)
        check(VALID.ljust(65537))
        with localcontext() as ctx:
            ctx.prec = 120
            for axis, tol in [("x_mm", "0.22"), ("y_mm", "0.22")]:
                for sign in (-1, 1):
                    edge = Decimal(str(GT["probes"][KEY][axis])) + sign * Decimal(tol)
                    check(token(axis, str(edge)), 1)
                    check(token(axis, f"{edge:E}"), 1)
                    check(token(axis, str(edge - sign * Decimal("1e-90"))), 1)
                    report = check(token(axis, str(edge + sign * Decimal("1e-90"))))
                    assert report["samples_passed"] == 23 and report["ranking_ok"]
                    assert report["samples"][KEY]["axes"][axis] == (
                        "high" if sign > 0 else "low"
                    )
        for raw in [
            "NaN",
            "Infinity",
            "-Infinity",
            "1e999",
            "1e-999",
            "1e1000",
            "1e" + "9" * 5000,
            "9" * 10000,
            str(10**400),
            "null",
            "[]",
            "{}",
            "true",
            "false",
            '"2.5"',
        ]:
            for axis in ("x_mm", "y_mm"):
                check(token(axis, raw))
        for bad in [
            None,
            b"\xff",
            "",
            "[]",
            "null",
            "1",
            "{",
            '"ok"',
            "true",
            VALID + "{}",
            "[" * 5000 + "]" * 5000,
            {},
            {"probes": []},
        ]:
            check(bad)
        for k in ["probes", KEY, "x_mm", "x_order"]:
            for pad in ["", " ", "\\t", "\\u00a0"]:
                check(VALID.replace(f'"{k}":', f'"{pad}{k}": null, "{k}":', 1))
            check(VALID.replace(f'"{k}":', f'"{k} ":', 1))
        check(VALID.replace('"x_mm":', '"\\u0078_mm":1,"x_mm":', 1))
        order = GT["x_order"]
        for item in [[], {}, None, True, 1, order[1], " " + order[0], "other"]:
            check({**GT, "x_order": [item, *order[1:]]})
        for bad in [order[::-1], order[:-1], order + order[:1], 1, None, {}, "invalid"]:
            check({**GT, "x_order": bad})
        for keys in [[], ["probes"], ["probes", KEY]]:
            for extra in (True, False):
                pred = deepcopy(GT)
                node = pred
                for key in keys:
                    node = node[key]
                if extra:
                    node["extra"] = 1
                else:
                    node.pop(next(iter(node)))
                check(pred)
        for bad in [None, [], True, 1, "abc"]:
            check({**GT, "probes": {**GT["probes"], KEY: bad}})
        check(VALID, 1)
    print(f"PASS: {count} verifier cases")


if __name__ == "__main__":
    main()
