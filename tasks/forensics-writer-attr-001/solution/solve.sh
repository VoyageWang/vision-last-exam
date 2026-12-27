#!/usr/bin/env bash
set -euo pipefail
workspace="${VLE_WORKSPACE_DIR:-/workspace}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"${VLE_PYTHON:-python3}" - --assets "$workspace/assets" --out "$workspace/answer.json" <<'PY'
#!/usr/bin/env python3
"""Unsupervised three-way handwriting attribution using only the supplied PNGs."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
from scipy.spatial.distance import cdist

GROUPS = ('natural', 'blockcaps', 'disguised')
PAIRS = ((0, 1), (0, 2), (1, 2))


def deskew(ink):
    """Find the small rotation minimizing the entropy of the row projection."""
    y, x = np.nonzero(ink)
    x = x.astype(float) - ink.shape[1] / 2

    def entropy(angle):
        r = np.deg2rad(angle)
        rows = np.rint(y * np.cos(r) - x * np.sin(r)).astype(int)
        hist = np.bincount(rows - rows.min()).astype(float)
        p = np.convolve(hist, [1, 2, 1]) / (4 * len(y))
        p = p[p > 0]
        return -np.dot(p, np.log(p))

    angle = min(np.linspace(-2.5, 2.5, 41), key=entropy)
    size = ink.shape[::-1]
    matrix = cv2.getRotationMatrix2D((size[0] / 2, size[1] / 2), angle, 1)
    return (cv2.warpAffine(ink * 255, matrix, size) >= 128).astype(np.uint8)


def chains(ink):
    contours = cv2.findContours(ink, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]
    return [c[:, 0] for c in contours if len(c) >= 30]


def hinge(contours, steps, scale):
    lengths = list(map(len, contours))
    points = np.vstack(contours)
    starts = np.repeat(np.cumsum([0] + lengths[:-1]), lengths)
    local = np.arange(len(points)) - starts
    n = np.repeat(lengths, lengths)

    def arm(step):
        dx, dy = (points[starts + (local + step) % n] - points).T
        return np.floor(np.arctan2(dy, dx) * (12 / np.pi)).astype(int) % 24

    def hist(step):
        bins = arm(-step) * 24 + arm(step)
        return np.bincount(bins, minlength=576) / len(points)

    features = []
    for length in steps:
        # Evaluate fractional chain lengths by mixing adjacent joint histograms.
        step = length * scale
        lo = int(step)
        f = step - lo
        features.append((1 - f) * hist(lo) + f * hist(lo + 1))
    return np.sqrt(np.concatenate(features) / len(steps))


def quill(ink, scale):
    """Approximate local pen width on distance ridges, paired with axial direction."""
    radii = cv2.distanceTransform(ink, cv2.DIST_L2, 5)
    ridge = (radii >= cv2.dilate(radii, np.ones((3, 3), np.uint8))) & (radii > 1)
    blur = cv2.GaussianBlur(ink.astype(np.float32), (0, 0), 1.5)
    gx = cv2.Sobel(blur, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(blur, cv2.CV_32F, 0, 1)

    def pool(a):
        return cv2.GaussianBlur(a, (0, 0), 3.5)[ridge]

    angle = 0.5 * np.arctan2(pool(2 * gx * gy), pool(gx * gx - gy * gy)) + np.pi / 2
    width = np.minimum(2 * radii[ridge] / scale, 15.99)
    h = np.histogram2d(angle, width, bins=(18, 16), range=((0, np.pi), (0, 16)))[0]
    h = cv2.GaussianBlur(np.pad(h, ((2, 2), (0, 0)), 'wrap'), (5, 5), 0.85)[2:-2]
    return np.sqrt((h / h.sum()).ravel())


def describe(im):
    ink = deskew((im < 128).astype(np.uint8))
    contours = chains(ink)
    # Area / boundary length scales linearly with magnification. Regularize
    # towards nominal scale because pen widths vary even at a fixed resolution.
    width = 2 * ink.sum() / sum(map(len, contours))
    scale = np.clip((width / 5.0) ** 0.5, 0.8, 1.25)
    return hinge(contours, (4, 7, 11, 14), scale), quill(ink, scale)


def pairwise(samples, quill_weight=0.5):
    # Keep both orientations until all three pair costs have been combined.
    result = []
    for a, b in PAIRS:
        shape = (len(samples[a]), len(samples[a][0]), len(samples[b]), len(samples[b][0]))
        def distances(k):
            left, right = [np.stack([view[k] for item in samples[g] for view in item])
                           for g in (a, b)]
            d = cdist(left, right, 'sqeuclidean').reshape(shape).transpose(0, 2, 1, 3)
            return d / np.median(d.min(axis=(2, 3)))
        result.append(distances(0) + quill_weight * distances(1))
    return result


def triples(nb, nd, bd):
    # Each queried image is used exactly once, so minimizing its two possible
    # orientations inside each triple preserves global orientation consistency.
    costs = (nb[:, :, None, 0, :, None] + nd[:, None, :, 0, None, :]
             + bd[None, :, :, :, :])
    return costs.min(axis=(3, 4))


def joint(cost):
    n, m, d = cost.shape
    assert m == d <= n
    ids = np.indices(cost.shape).reshape(3, -1)
    rows = (ids + np.array([0, n, n + m])[:, None]).ravel()
    cols = np.tile(np.arange(cost.size), 3)
    matrix = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n + m + d, cost.size))
    lower = np.r_[np.zeros(n), np.ones(m + d)]
    constraints = [LinearConstraint(matrix, lower, 1)]

    def optimize():
        fit = milp(cost.ravel(), integrality=1, bounds=Bounds(0, 1),
                   constraints=constraints, options={'mip_rel_gap': 0.0})
        if not fit.success:
            raise RuntimeError(fit.message)
        return fit

    best = optimize()
    chosen = best.x > 0.5
    # Exclude this exact attribution, not just one ordering of the variables.
    constraints.append(LinearConstraint(chosen.astype(float), ub=m - 1))
    runner_up = optimize()
    return ids[:, chosen], best.fun, runner_up.fun


def features(assets, names):
    samples = []
    for group, files in enumerate(names):
        row = []
        for name in files:
            im = cv2.imread(str(assets / (name + '.png')), cv2.IMREAD_GRAYSCALE)
            views = [describe(im)]
            if group:
                views.append(describe(cv2.rotate(im, cv2.ROTATE_180)))
            row.append(views)
        samples.append(row)
    return samples


def solve(assets, output):
    cv2.setNumThreads(1)
    names = [[f'{group}_{i:02d}' for i in range(1, count + 1)]
             for group, count in zip(GROUPS, (28, 16, 16))]
    cost = triples(*pairwise(features(assets, names)))
    assignment, best, second = joint(cost)
    print(f'cost={best:.8f} second={second:.8f} gap={second-best:.8f}')
    answer = {f'{GROUPS[g]}_to_natural': {names[g][row[g]]: names[0][row[0]]
                                        for row in assignment.T} for g in (1, 2)}
    output.write_text(json.dumps(answer, indent=2, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--assets', type=Path, default=Path('/workspace/assets'))
    parser.add_argument('--out', type=Path, default=Path('/workspace/answer.json'))
    args = parser.parse_args()
    solve(args.assets, args.out)
PY
