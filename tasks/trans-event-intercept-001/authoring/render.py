"""Publish only polarity rasters, clean references and one coarse cue per mixture."""

from pathlib import Path
import sys, json, subprocess
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tracks import events

REF = [269, 271, 194, 141, 301, 278]
# (log, sensor ms from clip start to approximate contact), target first.
SCENES = [
    [[185, 60], [233, -4], [309, -52]],
    [[265, 52], [286, -4], [240, 4]],
    [[197, 56], [154, 132], [264, 92]],
    [[232, 32], [277, 116], [142, 116]],
    [[159, 28], [169, 92], [147, 156]],
    [[256, 68], [275, 108], [304, -28]],
    [[148, 40], [186, 116], [266, 132]],
    [[288, 56], [206, -12], [150, 4]],
    [[246, 28], [187, 84], [215, 76]],
    [[202, 68], [237, 12], [192, -20]],
    [[145, 72], [260, -20], [254, 20]],
    [[300, 52], [299, -12], [298, -60]],
    [[190, 60], [168, -12], [183, 108]],
    [[173, 32], [157, 124], [151, 116]],
    [[276, 64], [307, 12], [236, 28]],
    [[231, 68], [205, 124], [282, 108]],
]
FIELDS = ["Y_mm", "Z_mm", "t_hit_ms"]
W, H = 384, 288
DURATION = 204


def warp(x, y, c):
    # Continuous projective/radial camera transform. Crop only sensor margins.
    x, y = x - 152.0, y - 120.0
    angle, scale = (-0.254, 1.093) if c else (0.193, 1.137)
    gain = (
        scale * (1 + 0.012 * (x * x + y * y) / 160**2) / (1 + 0.00007 * x - 0.00005 * y)
    )
    u = gain * (np.cos(angle) * x - np.sin(angle) * y)
    v = gain * (np.sin(angle) * x + np.cos(angle) * y)
    return W / 2 + (-u if c else u), H / 2 + v


def splats(path, start, length, seed):
    t, x, y, p, c = events(path).T
    ok = (t >= start) & (t < start + length)
    j = np.floor((t[ok] - start) / 2).astype(int)
    x, y, p, c = [a[ok] for a in (x, y, p, c)]
    # Integrate the unknown subpixel position over each sensor photosite by
    # independently sampling its aperture. No trajectory or polarity changes.
    x, y = np.array([x, y]) + np.random.default_rng(seed).uniform(
        -0.5, 0.5, (2, len(j))
    )
    u, v = np.empty_like(x), np.empty_like(y)
    for view in [0, 1]:
        m = c == view
        u[m], v[m] = warp(x[m], y[m], view)
    ix = np.floor(u).astype(int)
    iy = np.floor(v).astype(int)
    offsets = np.arange(-2, 4)

    def kernels(r):
        return np.exp(-0.5 * ((r[:, None] - offsets) / 0.78) ** 2)

    vals = (
        (kernels(v - iy)[:, :, None] * kernels(u - ix)[:, None, :] * 94)
        .round()
        .astype(np.int32)
    )
    good = (ix >= 2) & (ix < W - 3) & (iy >= 2) & (iy < H - 3)
    idx = ((j * H + iy) * (2 * W) + ix + W * c.astype(int)) * 3 + 2 * p.astype(int)
    return idx[good, None, None] + 3 * (offsets[:, None] * 2 * W + offsets), vals[good]


def compose(parts, length):
    a = np.zeros((length // 2, H, 2 * W, 3), np.uint8)
    for idx, vals in parts:
        # Pixel-wise saturating addition also for repeated events within a bin.
        loc, inv = np.unique(idx, return_inverse=True)
        counts = np.bincount(inv.ravel(), weights=vals.ravel())
        a.flat[loc] = np.minimum(255, a.flat[loc] + counts)
    return a


def encode(path, video):
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{2 * W}x{H}",
            "-r",
            "50",
            "-i",
            "-",
            "-map_metadata",
            "-1",
            "-an",
            "-c:v",
            "libx264rgb",
            "-threads",
            "3",
            "-crf",
            "0",
            "-preset",
            "fast",
            "-bsf:v",
            "filter_units=remove_types=6",
            "-fflags",
            "+bitexact",
            "-flags:v",
            "+bitexact",
            "-metadata:s:v",
            "encoder=",
            str(path),
        ],
        input=memoryview(video),
        check=True,
    )


def contact(a):
    b = a[(a[:, 1] > 115) & (a[:, 1] < 245)]
    return int(b[b[:, 2].argmax(), 0])


def cue(a, start):
    pt = [np.interp(start + 5, a[:, 0], f) for f in a[:, 1:3].T]
    return (np.round(np.array(warp(*pt, 0)) / 12) * 12).astype(int).tolist()


def make(root, tracks, scene, length):
    parts = []
    for k, lead in scene:
        a = tracks[str(k)]
        start = contact(a) - lead
        assert start >= a[0, 0] and start + length <= a[-1, 0] + 40
        parts.append(
            splats(root / str(k) / "binaryevents.log", start, length, 80211 + k)
        )
    return compose(parts, length)


def public(row, lead):
    return {f: row[f] for f in FIELDS[:2]} | {
        "t_hit_ms": round(row["t_hit_ms"] - row["contact"] + row["start"] + lead, 2)
    }


if __name__ == "__main__":
    root, meas, pool, task = map(Path, sys.argv[1:])
    data = json.loads(pool.read_text())
    tracks = dict(np.load(meas))
    assets = task / "environment/assets"
    refs = {}
    queries = {}
    labels = {}
    assert len(SCENES) == 16 and len(set(REF + [k for s in SCENES for k, _ in s])) == 54
    for i, k in enumerate(REF, 1):
        name = f"ref_{i:02d}"
        row = data[str(k)]
        lead = row["contact"] - row["start"]
        refs[name] = public(row, lead)
        video = make(root, tracks, [(k, lead)], 2 * round((row["t_hit_ms"] + 48) / 2))
        encode(assets / (name + ".mp4"), video)
    for i, scene in enumerate(SCENES, 1):
        k, lead = scene[0]
        name = f"throw_{i:02d}"
        row = data[str(k)]
        a = tracks[str(k)]
        assert contact(a) == row["contact"]
        labels[name] = public(row, lead)
        queries[name] = cue(a, contact(a) - lead)
        fraction = (DURATION - lead) / (labels[name]["t_hit_ms"] - lead)
        assert 0.30 <= fraction <= 0.48
        encode(assets / (name + ".mp4"), make(root, tracks, scene, DURATION))
    truth = {
        "throws": labels,
        **{
            key: sorted(labels, key=lambda k: labels[k][f])
            for key, f in zip(["depth_order", "height_order", "arrival_order"], FIELDS)
        },
    }
    for dest, obj in [
        (assets / "calibration.json", refs),
        (assets / "queries.json", queries),
        (task / "tests/gt.json", truth),
    ]:
        dest.write_text(json.dumps(obj, indent=2) + "\n")
