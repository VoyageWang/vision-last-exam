"""Build a one-contact-per-view robot localization test from DIGIT captures."""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

CAL = [6105, 7305, 6585, 14025, 15525, 21945, 23445, 30885, 31155, 30375, 17235, 24255]
# Archive row and a reproducible, unlabelled camera/illumination nuisance seed.
PROBE = [
    (33705, 1403386693),
    (36045, 1232309980),
    (35955, 245361552),
    (4005, 33009153),
    (36015, 203007491),
    (29535, 593038564),
    (35715, 280288699),
    (30495, 1695513550),
    (35745, 1395174617),
    (11775, 2072955594),
    (4035, 1289576183),
    (31725, 31975235),
    (2985, 1948795587),
    (14745, 867541439),
    (105, 705092100),
    (30705, 332153445),
    (30525, 1780952754),
    (33555, 314302009),
    (5955, 81243996),
    (2025, 349564683),
    (5835, 1822529511),
    (165, 1673106555),
    (31695, 71090011),
    (1125, 1214379010),
]
RANKED = [1, 2, 4, 6, 7, 8, 9, 11, 12, 13, 15, 17, 19, 22, 23, 24]


def render(im, seed):
    rng = np.random.default_rng(seed)
    angle = rng.uniform(0, 360)
    flip = rng.integers(2)
    m = cv2.getRotationMatrix2D((119.5, 159.5), angle, 1)
    m[0, 2] += 40
    if flip:
        m[:, 2] += 239 * m[:, 0]
        m[:, 0] *= -1
    y, x = np.mgrid[-1:1:320j, -1:1:240j].astype("f")
    a, b, c, d = rng.uniform(-1, 1, (4, 3))
    gain = 1 + 0.13 * a + 0.15 * b * x[:, :, None] + 0.15 * c * y[:, :, None]
    adj = im * gain + 18 * d
    rotated = cv2.warpAffine(adj, m, (320, 320), borderMode=cv2.BORDER_REFLECT_101)
    return np.clip(np.rint(rotated), 0, 255).astype("uint8")


def bench(row):
    x = float(row["x_mm"]) - 7.84
    y = float(row["y_mm"]) - 9.12
    a = np.deg2rad(31.72)
    return {
        "x_mm": round(float(x * np.cos(a) - y * np.sin(a)), 8),
        "y_mm": round(float(x * np.sin(a) + y * np.cos(a)), 8),
    }


def build(raw, task):
    assets = task / "environment/assets"
    assets.mkdir(parents=True, exist_ok=True)
    (task / "tests").mkdir(exist_ok=True)
    with (raw / "annotations.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    with (raw / "probe_data.csv").open() as stream:
        records = {r["img_name"]: r for r in csv.DictReader(stream)}
    meta = json.loads((raw / "metadata.json").read_text())
    assert meta["sensor_model"] == "DIGIT" and len(rows) == 36630
    cal, probes = {}, {}
    outside = 0
    for prefix, frames, data in [
        ("cal", [(n, None) for n in CAL], cal),
        ("probe", PROBE, probes),
    ]:
        for i, (n, seed) in enumerate(frames, 1):
            key = f"{prefix}_{i:02d}"
            row = rows[n]
            name = row["img_name"]
            assert name.startswith(f"{n}_") and Path(name).name == name
            assert all(
                float(row[k]) == float(records[name][k]) for k in ("x_mm", "y_mm")
            )
            u, v = float(row["x_px"]), float(row["y_px"])
            margin = min(u, 239 - u, v, 319 - v)
            im = cv2.imread(str(raw / name))
            assert im.shape == (320, 240, 3)
            if seed is not None:
                assert margin < 36
                outside += int(margin < 0)
                im = render(im, seed)
            else:
                assert margin >= 36
            Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)).save(
                assets / (key + ".png")
            )
            data[key] = bench(row)
    assert len({tuple(row.values()) for row in [*cal.values(), *probes.values()]}) == 36
    assert outside == 11
    ranked = [f"probe_{i:02d}" for i in RANKED]
    assert len({probes[k]["x_mm"] for k in ranked}) == len(ranked)
    public = {
        "probe_radius_mm": meta["probe_radius_mm"],
        "nominal_px_per_mm": meta["px_per_mm"],
        "calibration": cal,
        "rank_subset": ranked,
    }
    gt = {"probes": probes, "x_order": sorted(ranked, key=lambda k: probes[k]["x_mm"])}
    for path, data in [
        (assets / "calibration.json", public),
        (task / "tests/gt.json", gt),
    ]:
        path.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("task", type=Path)
    args = parser.parse_args()
    build(args.raw, args.task)
