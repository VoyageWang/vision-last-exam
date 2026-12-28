"""Isolate association and trajectory-model effects; score real answer files."""

from pathlib import Path
import json, subprocess, sys, tempfile
import cv2
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "solution"))
import predict as p

assets = root / "environment/assets"
refs = json.loads((assets / "calibration.json").read_text())
queries = json.loads((assets / "queries.json").read_text())


def load(k, single=False):
    return p.pair(p.extract(cv2.VideoCapture(str(assets / (k + ".mp4")))), single)


def closest(frames, cue, rig):
    # Give nearest-neighbor tracking a strong start: initialize the second
    # panel once using the calibrated rig, then track both independently.
    last = np.array(cue)
    other = None
    rows = []
    for (t, a, _), (_, b, _) in frames:
        u = a[np.linalg.norm(a[:, :2] - last, axis=1).argmin()]
        if other is None:
            err = (
                rig.right(b[:, :2])
                - rig.left(u[:2])
                + np.array([rig.fb / np.median(rig.depth), 0])
            )
        else:
            err = b[:, :2] - other
        v = b[np.linalg.norm(err, axis=1).argmin()]
        last, other = u[:2], v[:2]
        rows.append([t, *u[:3], *v[:3]])
    return np.array(rows)


def centroid(frames):
    return np.array(
        [
            [t, *a, np.mean(u[:, 2]), *b, np.mean(v[:, 2])]
            for (t, u, a), (_, v, b) in frames
        ]
    )


def monocular(a):
    # Unrectified left trajectory, nominal gate at a quarter of the panel.
    # No reference readings, parallax, or right-view observations in this fit.
    b = a[a[:, 0] > 90]
    t = (b[:, 0] - 150) / 1000
    fit = p.poly(t, b[:, 1:3], 2)
    grid = np.linspace(t.max(), 0.6, 6001)
    x, y = p.at(grid, fit).T
    j = np.argmin(abs(x - 384 / 4))
    scale = 25 / np.median(b[:, 3])
    return np.array([340 * scale, (110 - y[j]) * scale, 150 + 1000 * grid[j]])


def score(pred):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "answer.json").write_text(
            json.dumps(p.format_answer(pred), allow_nan=False)
        )
        subprocess.run(
            [
                sys.executable,
                "-I",
                str(root / "tests/evaluate.py"),
                "--gt",
                str(root / "tests/gt.json"),
                "--pred",
                str(path / "answer.json"),
                "--report",
                str(path / "report.json"),
                "--reward",
                str(path / "reward.txt"),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        report = json.loads((path / "report.json").read_text())
        assert len(report["throws"]) == 16
        errors = np.array(
            [
                [float(d["absolute_error"][key]) for key in p.FIELDS]
                for d in report["throws"].values()
            ]
        )
        return dict(
            reward=report["reward"],
            within=sum(d["pass"] for d in report["throws"].values()),
            **report["orders"],
            max_errors=errors.max(0).tolist(),
        )


if __name__ == "__main__":
    rig = p.Rig(refs, {k: p.clean(load(k, True)) for k in refs})
    modes = {k: {} for k in ["full", "centroid", "nearest", "linear", "monocular"]}
    for k, cue in queries.items():
        frames = load(k)
        track = rig.associate(frames, cue)
        near = closest(frames, cue, rig)
        modes["full"][k] = rig.predict(track)
        modes["centroid"][k] = rig.predict(centroid(frames))
        modes["nearest"][k] = rig.predict(near)
        modes["linear"][k] = rig.predict(track, "linear")
        modes["monocular"][k] = monocular(near)
    for name, answers in modes.items():
        result = score(answers)
        print(name, json.dumps(result), flush=True)
        assert result["reward"] == int(name == "full")
        if name == "full":
            assert np.all(
                np.array(result["max_errors"]) <= 0.65 * np.array([20, 15, 6])
            )
