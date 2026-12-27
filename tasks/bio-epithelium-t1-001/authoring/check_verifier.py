"""Regression checks against an already scored blind answer; never used by the solver."""

import json
import runpy
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory


def check(answer, tmp):
    tests = Path(__file__).resolve().parents[1] / "tests"
    gt = json.loads((tests / "gt.json").read_text(), parse_float=Decimal)
    angle = runpy.run_path(str(tests / "evaluate.py"))["correct_angle"]
    assert angle(Decimal("358.5"), Decimal(1))
    assert angle(Decimal("1.5"), Decimal(359))
    assert not angle(Decimal("358.4999999999999999999999999999999999"), Decimal(1))
    assert not angle(Decimal("1.5000000000000000000000000000000001"), Decimal(359))
    path, report, reward = [tmp / name for name in ["answer.json", "report.json", "reward.txt"]]
    trials = []

    def trial(raw, expected=0):
        if raw is not None:
            path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
        report.unlink(missing_ok=True)
        reward.unlink(missing_ok=True)
        subprocess.run(
            [sys.executable, "-I", tests / "evaluate.py", path, report, reward], check=True, timeout=5
        )
        assert int(reward.read_text()) == json.loads(report.read_text())["reward"] == expected
        trials.append(expected)

    trial(None)
    path.symlink_to(answer.resolve())
    trial(None)
    path.unlink()
    raw = json.dumps(json.loads(answer.read_text()))
    trial(raw, 1)
    for malformed in ["", b"\xff", "[]", "{", raw + "{}", "[" * 2000 + "]" * 2000, raw + " " * 262145]:
        trial(malformed)
    for key in ["mirrored", " mirrored", "mirrored ", "", " ", "extra"]:
        trial(raw.replace('"mirrored":', json.dumps(key) + ': 0, "mirrored":', 1))
    obj = json.loads(raw)
    stem = next(iter(obj))
    original = obj[stem]["rotation_deg"]
    target = gt[stem]["rotation_deg"]
    for token in [
        "NaN",
        "Infinity",
        "-Infinity",
        "true",
        "null",
        "360",
        "-0.01",
        "1e1000000",
        f'"{original}"',
    ]:
        trial(raw.replace(str(original), token, 1))
    for sign in (-1, 1):
        boundary = target + sign * Decimal("2.5")
        trial(raw.replace(str(original), str(boundary), 1), 1)
        trial(raw.replace(str(original), str(boundary.scaleb(3)) + "e-3", 1), 1)
        trial(raw.replace(str(original), str(boundary) + "0" * 50 + "1", 1), int(sign < 0))
    for key in ["division_frame", "extrusion_frame"]:
        clip, seed = next((c, k) for c in gt for k, cell in gt[c]["cells"].items() if key in cell)
        center = gt[clip]["cells"][seed][key]
        tol = 2 if key == "division_frame" else 3
        for delta in (-tol - 1, -tol, tol, tol + 1):
            obj = json.loads(raw)
            obj[clip]["cells"][seed][key] = center + delta
            trial(json.dumps(obj), int(abs(delta) <= tol))
    for value in [True, 0.0, 2, "1"]:
        obj = json.loads(raw)
        obj[stem]["mirrored"] = value
        trial(json.dumps(obj))
    obj = json.loads(raw)
    edges = obj[stem]["final_adjacencies"]
    edges[0].reverse()
    trial(json.dumps(obj), 1)
    edges.append(edges[0][::-1])
    trial(json.dumps(obj))
    obj = json.loads(raw)
    obj[stem]["snapshot"] = obj[list(obj)[1]]["snapshot"]
    trial(json.dumps(obj))
    obj = json.loads(raw)
    obj[stem]["cells"]["C01"]["extra"] = 0
    trial(json.dumps(obj))
    print(
        len(trials),
        "verifier processes exited cleanly;",
        sum(trials),
        "accepted;",
        trials.count(0),
        "rejected; wrap tests passed",
    )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        check(Path(sys.argv[1]), Path(directory))
