"""Offline stereo measurements from the real ATIS logs (milliseconds)."""

from pathlib import Path
import sys
import numpy as np


def events(path):
    tick, word = np.fromfile(path, "<u4").reshape(-1, 2).T
    t = (tick - tick[0]) * 0.00008
    x, y = word >> 1 & 2047, word >> 12 & 1023
    ok = (word < 1 << 23) & (x < 304) & (y < 240)
    return np.column_stack((t[ok], x[ok], y[ok], 1 - (word[ok] & 1), word[ok] >> 22))


def centers(ev, ts):
    idx = ev[:, 0].searchsorted(np.r_[ts - 4, ts[-1] + 4])
    bins = [ev[a:b] for a, b in zip(idx, idx[1:])]
    rough = np.array(
        [np.median(b[:, 1:3], axis=0) if len(b) > 30 else [np.nan] * 2 for b in bins]
    )
    out = np.full((len(ts), 4), np.nan)
    for i, b in enumerate(bins):
        if i < 1 or i == len(ts) - 1 or not np.isfinite(rough[i, 0]):
            continue
        v = (rough[i + 1] - rough[i - 1]) / 16
        if not np.isfinite(v).all() or np.linalg.norm(v) > 1.5:
            continue
        p = b[:, 1:3] - v * (b[:, 0:1] - ts[i])
        p = p[np.linalg.norm(p - rough[i], axis=1) < 12]
        if len(p) < 25:
            continue
        # Fit a moving limb, then suppress interior trails and outliers.
        A = np.column_stack((2 * p, np.ones(len(p))))
        sq = (p * p).sum(1)
        w = np.ones((len(p), 1))
        for _ in range(4):
            q = np.linalg.lstsq(A * w, sq * w[:, 0], rcond=None)[0]
            r = np.sqrt(max(0, q[2] + q[:2] @ q[:2]))
            dr = np.linalg.norm(p - q[:2], axis=1) - r
            w = 1 / np.sqrt(1 + (dr[:, None] / 0.85) ** 2)
        out[i] = *q[:2], r, np.median(abs(dr))
    return out


def track(path):
    ev = events(path)
    ts = np.arange(4, ev[-1, 0] - 4, 8.0)
    data = np.column_stack([ts] + [centers(ev[ev[:, 4] == k], ts) for k in [0, 1]])
    data = data[np.isfinite(data).all(1)]
    return data[
        (data[:, 1] > 12)
        & (abs(data[:, 1] - data[:, 5] - 12) < 9)
        & (abs(data[:, 2] - data[:, 6] - 6) < 5)
    ]


if __name__ == "__main__":
    root = Path(sys.argv[1])
    np.savez(
        sys.argv[2],
        **{str(i): track(root / str(i) / "binaryevents.log") for i in range(139, 311)},
    )
