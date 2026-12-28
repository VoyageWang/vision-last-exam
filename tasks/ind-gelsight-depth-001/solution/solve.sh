#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -I - <<'PYTHON'
"""Continuous bench-frame localization from contact images only."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)


def read(path):
    return cv2.imread(str(path)).astype("f")


def pose(angle, flip):
    m = cv2.getRotationMatrix2D((119.5, 159.5), angle, 1)
    m[0, 2] += 40
    if flip:
        m[:, 2] += 239 * m[:, 0]
        m[:, 0] *= -1
    return m


def high(im):
    return cv2.GaussianBlur(im, (5, 5), 1) - cv2.GaussianBlur(im, (0, 0), 7)


def align(im, base):
    # Robust rotation and parity search on spatial band-pass texture.
    ref = high(base)
    q = high(im)

    def search(candidates, stride):
        y, x = np.mgrid[12:308:stride, 12:228:stride].astype("f")
        r = ref[12:308:stride, 12:228:stride]
        r = r.clip(-5, 5)

        def score(pair):
            a, b = pose(*pair).astype("f")
            v = cv2.remap(
                q,
                a[0] * x + a[1] * y + a[2],
                b[0] * x + b[1] * y + b[2],
                cv2.INTER_LINEAR,
            )
            return np.minimum(((v.clip(-6, 6) - r) ** 2).sum(2), 28).mean()

        return sorted(candidates, key=score)

    first = search([(i, j) for i in range(0, 360, 2) for j in [0, 1]], 9)[:5]
    second = search([(a + i * 0.25, f) for a, f in first for i in range(-5, 6)], 5)[0]
    best = search([(second[0] + i * 0.025, second[1]) for i in range(-10, 11)], 3)[0]
    m = pose(*best)
    flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    return cv2.warpAffine(im, m, (240, 320), flags=flags), cv2.warpAffine(
        np.ones(im.shape[:2], "f"), m, (240, 320), flags=flags
    ) > 0.999


def fit_drift(im, base, valid):
    # For each channel robustly regress I against B, xB, yB and 1.
    # Downweight the contact and invert the smooth gain before decoding.
    h, w = base.shape[:2]
    y, x = np.mgrid[-1 : 1 : complex(h), -1 : 1 : complex(w)].astype("f")
    basis = np.stack([np.ones_like(x), x, y], 2)
    pred = np.empty_like(im)
    for c in range(3):
        b = base[:, :, c]
        m = np.dstack([b[:, :, None] * basis, np.ones_like(x)])
        mask = valid[::3, ::3]
        A = m[::3, ::3][mask].astype(float)
        v = im[::3, ::3, c][mask].astype(float)
        wt = np.ones(len(v))
        for k in range(5):
            coef = np.linalg.lstsq(A * wt[:, None], v * wt, rcond=None)[0]
            err = v - A @ coef
            wt = np.minimum(1, 5 / (abs(err) + 0.001))
        pred[:, :, c] = (im[:, :, c] - coef[3]) / np.clip(
            (basis @ coef[:3]), 0.45, 1.8
        ) - b
    return cv2.GaussianBlur(pred * valid[:, :, None], (11, 11), 2)


def rigid(xy, uv, scale):
    # Orthogonal Procrustes allows the image and bench to have opposite handedness.
    a = xy - xy.mean(0)
    b = uv - uv.mean(0)
    u, _s, v = np.linalg.svd(a.T @ b)
    T = u @ v * scale
    return T, uv.mean(0) - xy.mean(0) @ T


def centroid(d):
    q = np.maximum(np.linalg.norm(d, axis=2) - 12, 0)
    h, w = q.shape
    return np.array([q.sum(0) @ np.arange(w), q.sum(1) @ np.arange(h)]) / (
        q.sum() + 1e-6
    )


class Model:
    def __init__(self, ims, xy, scale, radius):
        self.h, self.w = ims[0].shape[:2]
        self.valid = np.ones((self.h, self.w), bool)
        self.radius = radius * scale
        self.base = np.median(ims, axis=0)
        self.fields = np.array([fit_drift(im, self.base, self.valid) for im in ims])
        self.T, self.origin = rigid(
            xy, np.array([centroid(d) for d in self.fields]), scale
        )
        self.centers = xy @ self.T + self.origin
        self.half = int(self.radius * 1.5)
        m = self.half
        self.templates = np.array(
            [
                cv2.getRectSubPix(d, (2 * m + 1, 2 * m + 1), tuple(uv))
                for d, uv in zip(self.fields, self.centers)
            ]
        )
        y, x = np.mgrid[-m : m + 1, -m : m + 1]
        self.rel = np.stack((x, y), 2)

    def bench(self, uv):
        return (uv - self.origin) @ np.linalg.inv(self.T)

    def locate(self, d, valid):
        m = self.half
        seed = centroid(d)
        padded = np.pad(d, ((m * 2, m * 2), (m * 2, m * 2), (0, 0)))
        coverage = np.pad(valid.astype("f"), m * 2)
        # Normalized vector correlation, allowing for invisible parts.
        center = seed
        for _ in range(3):
            dist2 = ((self.centers - center) ** 2).sum(1)
            weights = np.exp(-(dist2 - dist2.min()) / (55**2))
            weights /= weights.sum()
            temp = np.einsum("i,ijkl->jkl", weights, self.templates).astype("f")
            u, v = np.rint(center).astype(int)
            u = np.clip(u, 0, self.w)
            v = np.clip(v, 0, self.h)
            box = np.s_[v : v + 4 * m + 1, u : u + 4 * m + 1]
            dot = cv2.matchTemplate(padded[box], temp, cv2.TM_CCORR)
            norm = cv2.matchTemplate(coverage[box], (temp**2).sum(2), cv2.TM_CCORR)
            score = dot / np.sqrt(np.maximum(norm, 0.09 * (temp**2).sum()))
            j, i = np.unravel_index(score.argmax(), score.shape)
            center = np.array([u + i - m, v + j - m], float)
        template = center.copy()
        # Fit a local quadratic inverse photometric map from BGR changes to
        # the two transverse components of the sphere normal. The calibration
        # locations closest to the initial center carry the most weight.
        rel = self.rel / self.radius
        train = (rel**2).sum(2) < 0.86**2
        rgb = self.templates[:, train] / 50
        f = self.feat(rgb)
        W = weights[:, None, None]
        A = f.reshape(-1, f.shape[-1])
        B = (f * W).reshape(A.shape)
        beta = np.linalg.solve(
            A.T @ B + np.eye(A.shape[1]) * 0.5, (f * W).sum(0).T @ (-rel[train])
        )
        # The in-plane components of the inward unit normal on a sphere are
        # (center - pixel) / radius. Each visible normal thus votes for a center
        # even off the canvas. Alternate a visible-cap contrast fit with a damped
        # least-squares update, reselecting the support at each iteration.
        for _ in range(2):
            u, v = np.rint(center).astype(int)
            box = np.s_[v + m : v + 3 * m + 1, u + m : u + 3 * m + 1]
            r = self.rel + [u, v] - center
            use = ((r**2).sum(2) < (0.84 * self.radius) ** 2) & (coverage[box] > 0)
            if use.sum() < 25:
                break
            obs = padded[box][use]
            ref = temp[use]
            amplitude = np.clip(np.sum(obs * ref) / (np.sum(ref**2) + 1), 0.45, 1.7)
            n = self.feat(obs / (50 * amplitude)) @ beta
            residual = r[use] + self.radius * n
            center += residual.mean(0) * 0.5
        return seed, template, center

    @staticmethod
    def feat(rgb):
        b, g, r = np.moveaxis(rgb, -1, 0)
        return np.stack(
            [b, g, r, b * b, g * g, r * r, b * g, b * r, g * r, np.ones_like(b)], -1
        )


def calibrate(assets):
    meta = json.loads((assets / "calibration.json").read_text())
    labels = meta["calibration"]
    xy = np.array([[row["x_mm"], row["y_mm"]] for row in labels.values()])
    ims = [read(assets / (k + ".png")) for k in labels]
    return Model(ims, xy, meta["nominal_px_per_mm"], meta["probe_radius_mm"]), meta[
        "rank_subset"
    ]


def answer(points, ranked):
    probes = {
        k: {"x_mm": round(float(x), 7), "y_mm": round(float(y), 7)}
        for k, (x, y) in points.items()
    }
    return {
        "probes": probes,
        "x_order": sorted(ranked, key=lambda k: probes[k]["x_mm"]),
    }


def solve(assets):
    model, ranked = calibrate(assets)
    points = {}
    for path in sorted(assets.glob("probe_*.png")):
        im, valid = align(read(path), model.base)
        d = fit_drift(im, model.base, valid)
        _, _, center = model.locate(d, valid)
        points[path.stem] = model.bench(center)
    return answer(points, ranked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", type=Path, default=Path("/workspace/assets"))
    parser.add_argument("--out", type=Path, default=Path("/workspace/answer.json"))
    args = parser.parse_args()
    args.out.write_text(json.dumps(solve(args.assets), indent=2) + "\n")
PYTHON
