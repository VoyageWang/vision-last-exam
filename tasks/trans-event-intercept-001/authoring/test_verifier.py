"""Exercise the real shell entry point, including exact decimal limits."""

from copy import deepcopy
from decimal import Decimal, localcontext
import json
import os
from pathlib import Path
import subprocess
import tempfile

TESTS = Path(__file__).resolve().parents[1] / "tests"
TRUTH = json.loads((TESTS / "gt.json").read_text())
GOOD = json.dumps(TRUTH)
CASES = 0


def check(content=None, expected=0, prepare=None):
    global CASES
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        answer = path / "answer.json"
        if prepare:
            prepare(answer)
        elif content is not None:
            answer.write_bytes(
                content if isinstance(content, bytes) else content.encode()
            )
        (path / "reward.txt").write_text(str(1 - expected))
        proc = subprocess.run(
            ["bash", str(TESTS / "test.sh")],
            cwd=tmp,
            timeout=5,
            env={**os.environ, "VLE_LOG_DIR": tmp, "VLE_WORKSPACE_DIR": tmp},
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0 and not proc.stderr, (CASES, proc.stderr)
        assert (path / "reward.txt").read_text() == str(expected) + "\n", (
            CASES,
            proc.stdout,
        )
        report = json.loads((path / "report.json").read_text())
        assert report["reward"] == expected
        if expected:
            assert len(report["throws"]) == 16 and all(report["orders"].values())
        CASES += 1
        return report


def changed(key, field, token):
    data = deepcopy(TRUTH)
    data["throws"][key][field] = "MARKER"
    return json.dumps(data).replace('"MARKER"', token)


if __name__ == "__main__":
    check(GOOD, 1)
    check(GOOD.ljust(65536), 1)
    check(GOOD.ljust(65537))
    check()
    check(prepare=lambda p: p.mkdir())
    check(prepare=lambda p: p.symlink_to(TESTS / "gt.json"))
    check(prepare=os.mkfifo)
    for bad in (
        "",
        "{",
        "[]",
        "true",
        "null",
        "{}",
        GOOD + "{}",
        b"\xff",
        "\ufeff" + GOOD,
        "[" * 3000 + "]" * 3000,
        '{"throws":{},' + GOOD[1:],
        '{" throws ":{},' + GOOD[1:],
        GOOD.replace('"throw_01":', '"throw_01":{},"throw_01":', 1),
        GOOD.replace('"Y_mm":', '"\\u0059_mm":0,"Y_mm":', 1),
        GOOD.replace('"Z_mm":', '"Z_mm\\u00a0":0,"Z_mm":', 1),
        GOOD.replace('"Z_mm":', '" Z_mm":', 1),
    ):
        check(bad)
    for token in [
        "NaN",
        "Infinity",
        "-Infinity",
        "false",
        "true",
        "null",
        "[]",
        "{}",
        '"0"',
        "1e400",
        str(10**400),
        "-1e400",
        "1e999",
        "1e-1001",
        "-1e1001",
        "9" * 5000,
        "1e" + "9" * 49,
        "0.1e" + "0" * 125,
        "[{}]",
    ]:
        check(changed("throw_01", "Y_mm", token))
    for field, key, limit in [
        ("Y_mm", "depth_order", 20),
        ("Z_mm", "height_order", 15),
        ("t_hit_ms", "arrival_order", 6),
    ]:
        with localcontext() as ctx:
            ctx.prec = 110
            for sign in [-1, 1]:
                # Move an extreme outward to preserve consistency with all orders.
                name = TRUTH[key][0 if sign == -1 else -1]
                edge = Decimal(str(TRUTH["throws"][name][field])) + sign * limit
                check(changed(name, field, str(edge)), 1)
                check(changed(name, field, str(edge - sign * Decimal("1e-85"))), 1)
                result = check(
                    changed(name, field, str(edge + sign * Decimal("1e-85")))
                )
                assert not result["throws"][name]["pass"] and all(
                    result["orders"].values()
                )
        for bad in (
            None,
            True,
            1,
            {},
            [{}] * 16,
            [[[]]] * 16,
            TRUTH[key][:-1] + [[TRUTH[key][-1]]],
            TRUTH[key][::-1],
            TRUTH[key][1:],
            TRUTH[key][:1] * 16,
        ):
            check(json.dumps({**TRUTH, key: bad}))
        names = TRUTH[key]
        a, b = min(
            zip(names, names[1:]),
            key=lambda pair: (
                TRUTH["throws"][pair[1]][field] - TRUTH["throws"][pair[0]][field]
            ),
        )
        result = check(changed(a, field, str(TRUTH["throws"][b][field])))
        assert result["throws"][a]["pass"] and not result["orders"][key]
    for row in (None, True, [], {}, "bad", dict(TRUTH["throws"]["throw_01"], extra=3)):
        check(json.dumps({**TRUTH, "throws": {**TRUTH["throws"], "throw_01": row}}))
    check(json.dumps({**TRUTH, "extra": False}))
    check(json.dumps({**TRUTH, "throws": []}))
    check(GOOD.replace("throw_01", "throw_00"))
    print(f"PASS: {CASES} verifier regressions")
