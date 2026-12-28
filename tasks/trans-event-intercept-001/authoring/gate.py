"""Measure crossings from paired full logs, never extrapolating a censored query."""

import numpy as np
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import REF, SCENES

# Fixed instrument-calibration split. No event in a published video is used.
CALIBRATION = [
    143,
    149,
    153,
    167,
    171,
    175,
    176,
    177,
    180,
    199,
    200,
    201,
    203,
    204,
    207,
    213,
    220,
    222,
    226,
    228,
    230,
    235,
    241,
    242,
    244,
    249,
    251,
    253,
    257,
    258,
    259,
    262,
    267,
    268,
    270,
    281,
    284,
    290,
    293,
    294,
    296,
    302,
    303,
    306,
    310,
    152,
    166,
    274,
    279,
    214,
    146,
    174,
]


def measure(a):
    # First rebound, before the ball approaches the gate.
    region = a[(a[:, 1] > 115) & (a[:, 1] < 240)]
    if len(region) < 10:
        return
    bounce = region[region[:, 2].argmax()]
    if bounce[2] < 140:
        return
    # Symmetric local fit in image abscissa: use both sides of a fixed ray plane.
    g = a[(abs(a[:, 1] - 48) < 14) & (a[:, 4] < 0.52) & (a[:, 8] < 0.52)]
    if len(g) < 7 or g[:, 1].min() > 42 or g[:, 1].max() < 54:
        return
    x = g[:, 1] - 48
    t, v, disp, r = np.polyfit(
        x, np.c_[g[:, 0], g[:, 2], g[:, 1] - g[:, 5], (g[:, 3] + g[:, 7]) / 2], 2
    )[-1]
    if not 310 < t - bounce[0] < 520 or v > 128 or g[:, 2].max() > 142:
        return
    return np.array([bounce[0], bounce[1], t, v, disp, r])


def labels(data):
    rows = {k: m for k, a in data.items() if (m := measure(a)) is not None}
    # At the gate, estimate the local stereo zero point & disparity-to-radius
    # scale empirically against paired limb measurements. Allow for vertical skew.
    # Fit on disjoint logs so no query observation affects public calibration.
    assert set(CALIBRATION).isdisjoint(REF + [k for scene in SCENES for k, _ in scene])
    training = [rows[str(k)] for k in sorted(CALIBRATION)]
    _, _, _, v, d, r = np.array(training).T
    design = np.c_[d, v - 100, (v - 100) ** 2, np.ones(len(v))]
    coef = np.linalg.lstsq(design, r, rcond=None)[0]
    print(
        "gate calibration",
        len(v),
        coef,
        "radius residual RMS",
        np.std(design @ coef - r),
    )
    result = {}
    for k, (tb, xb, th, v, d, r) in rows.items():
        radius = np.dot([d, v - 100, (v - 100) ** 2, 1], coef)
        scale = 25 / radius
        # Local weak-perspective gate gauge (effective focal distance 300 px).
        start = int(tb) - (36 + 4 * (int(k) * 7 % 8))
        result[k] = dict(
            start=start,
            contact=int(tb),
            x=round(xb, 2),
            r=round(r, 3),
            Y_mm=round(300 * scale, 2),
            Z_mm=round((100 - v) * scale, 2),
            t_hit_ms=round(th - start, 2),
        )
    return result


if __name__ == "__main__":
    result = labels(np.load(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + "\n")
