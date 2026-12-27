"""Match open-set fields and reconstruct branching and terminating face tracks."""

import itertools
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment
from skimage.segmentation import watershed

GRID = np.indices((384, 384), dtype=np.float32)[::-1].transpose(1, 2, 0).copy()


def read_movie(path):
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame[:, :, 1].astype("f"))
    cap.release()
    return frames


def normalize(frame, sigma):
    smooth = cv2.GaussianBlur(frame, (0, 0), sigma)
    field = cv2.boxFilter(smooth, -1, (35, 35))
    return ((smooth - field) / np.maximum(15, field - 16)).astype("f")


def display(signal):
    return np.clip(100 + 95 * signal, 0, 255).astype("uint8")


def enhance(signal):
    # Negative curvature normal to a ridge, irrespective of its tangent.
    smooth = cv2.GaussianBlur(signal, (0, 0), 1.25)
    xx = cv2.Sobel(smooth, -1, 2, 0)
    yy = cv2.Sobel(smooth, -1, 0, 2)
    xy = cv2.Sobel(smooth, -1, 1, 1)
    ridge = (cv2.magnitude(xx - yy, 2 * xy) - xx - yy) * 0.5
    return display(signal + 0.38 * ridge)


def restore(frames):
    # Estimate adjacent motion on low-pass images, compose the maps and
    # resample the higher-frequency data only once per temporal neighbor.
    signals = [normalize(f, 0.95) for f in frames]
    small = [cv2.resize(display(cv2.GaussianBlur(s, (0, 0), 1.1)), (192, 192)) for s in signals]
    flow = {}
    for i in range(1, len(frames)):
        for a, b in [(i - 1, i), (i, i - 1)]:
            v = cv2.calcOpticalFlowFarneback(small[a], small[b], None, 0.5, 2, 17, 3, 5, 1.2, 0)
            flow[a, b] = 2 * cv2.resize(v, (384, 384))
    result = []
    for i, s in enumerate(signals):
        total = s.copy()
        weight = 1.0
        for step in (-1, 1):
            coords = GRID
            j = i
            for d in range(1, 1 + (4 if i in (0, len(frames) - 1) else 3)):
                if (j, j + step) not in flow:
                    break
                delta = cv2.remap(flow[j, j + step], coords, None, cv2.INTER_LINEAR)
                coords = coords + delta
                j += step
                w = 1 - 0.12 * d
                total += w * cv2.remap(
                    signals[j], coords, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
                )
                weight += w
        result.append(enhance(total / weight))
    return result


def signature(frame, scales):
    angle = np.deg2rad(np.arange(360))
    basis = np.stack([np.cos(angle), -np.sin(angle)], -1)
    radial = np.array(scales)[:, None] * np.arange(26, 158, 3)
    coord = 191.5 + radial.reshape(-1, 1, 1) * basis
    f = cv2.GaussianBlur(frame.astype("f"), (0, 0), 2.0)
    f -= cv2.GaussianBlur(f, (0, 0), 7.0)
    sample = cv2.remap(f, coord.astype("f"), None, cv2.INTER_LINEAR).reshape(len(scales), -1, 360)
    sample /= np.sqrt((sample**2).sum((1, 2), keepdims=True))
    return np.fft.rfft(sample, axis=-1).astype("complex64")


SCALES = np.linspace(0.88, 1.12, 13)


def pool_images(paths):
    pool = {}
    for path in paths:
        snap = enhance(normalize(cv2.imread(str(path), 0).astype("f"), 1.13))
        pool[path.name] = snap, signature(snap, SCALES)
    return pool


def candidates(last, pool):
    spectra = [signature(im, [1.0]).conj() for im in (last, last[:, ::-1])]
    ranking = []
    for name, (_, snap) in pool.items():
        peaks = []
        for mirror, query in enumerate(spectra):
            score = np.fft.irfft((snap * query).sum(1), axis=1)
            k, d = np.unravel_index(score.argmax(), score.shape)
            peaks.append((float(score[k, d]), mirror, float(d), SCALES[k]))
        ranking.append((*max(peaks), name))
    return sorted(ranking, reverse=True)


def matrix(mirror, angle, scale):
    a = cv2.getRotationMatrix2D((191.5, 191.5), angle, scale)
    if mirror:
        a = a @ np.array([[-1.0, 0.0, 383.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    return a


def align(snap, a, mode=cv2.INTER_LINEAR):
    return cv2.warpAffine(snap, a, (384, 384), flags=cv2.WARP_INVERSE_MAP | mode)


def refine(last, snap, mirror, angle, scale):
    # Robustly fit a similarity around the optical center to local motions.
    query = last[:, ::-1].copy() if mirror else last
    xy = GRID[18:-18:6, 18:-18:6].reshape(-1, 2) - 191.5
    inside = np.linalg.norm(xy, axis=1) < 161
    z = xy[inside, 0] - 1j * xy[inside, 1]
    for _ in range(3):
        target = align(snap, matrix(0, angle, scale))
        flow = cv2.calcOpticalFlowFarneback(query, target, None, 0.5, 3, 35, 4, 5, 1.2, 0)
        v = flow[18:-18:6, 18:-18:6].reshape(-1, 2)[inside]
        disp = v[:, 0] - 1j * v[:, 1]
        keep = np.ones(len(z), bool)
        for _ in range(3):
            r = np.vdot(z[keep], disp[keep]) / np.vdot(z[keep], z[keep])
            err = np.abs(disp - r * z)
            keep = err <= np.percentile(err, 80)
        angle += np.rad2deg(np.angle(1 + r))
        scale *= abs(1 + r)
    return float(angle % 360), matrix(mirror, angle, scale)


def segment(ridge):
    # H-minima via geodesic erosion; suppress small basins on thick junctions.
    ridge = cv2.GaussianBlur(ridge, (0, 0), 1.2)
    h = 24
    floor = cv2.add(ridge, h)
    for _ in range(36):
        floor = cv2.max(ridge, cv2.erode(floor, None))
    markers = cv2.connectedComponents((floor.astype("i") - ridge >= h).astype("uint8"))[1]
    labels = watershed(ridge, markers)
    keep = np.bincount(labels.ravel()) >= 90
    keep[0] = False
    if keep[1:].all():
        return labels
    markers = (np.cumsum(keep) * keep)[markers].astype(np.int32)
    return watershed(ridge, markers)


def link(old, new, before, after, shift=None):
    # Reverse flow pulls the old mosaic into the new coordinate system.
    initial = None if shift is None else np.full_like(GRID, -np.array(shift))
    flags = 0 if shift is None else cv2.OPTFLOW_USE_INITIAL_FLOW
    flow = cv2.calcOpticalFlowFarneback(after, before, initial, 0.5, 3, 25, 3, 5, 1.2, flags)
    advected = cv2.remap(old.astype("f"), GRID + flow, None, cv2.INTER_NEAREST).astype("i")
    n, m = old.max() + 1, new.max() + 1

    def overlap(a):
        return np.bincount((a * m + new).ravel(), minlength=n * m).reshape(n, m)

    count = overlap(advected) if shift is not None else 0.88 * overlap(advected) + 0.12 * overlap(old)
    area_a = count.sum(axis=1)[:, None]
    area_b = count.sum(axis=0)
    dice = 2 * count / np.maximum(1, area_a + area_b)
    dice[0, :] = dice[:, 0] = 0
    rows, cols = linear_sum_assignment(dice, maximize=True)
    best = dice.argmax(axis=1)
    good = dice[rows, cols] > 0.35
    best[rows[good]] = cols[good]
    # A split inherits most of two new faces. A disappearing face instead
    # loses its support and gets absorbed into neighboring territories.
    i = np.arange(n)
    k = count.argmax(axis=1)
    cover = count[i, k] / np.maximum(1, area_b[k])
    primary = count[i, k].copy()
    count[i, k] = 0
    j = count.argmax(axis=1)
    second = count[i, j]
    size = area_a[:, 0]
    split = (
        (second > 0.16 * size)
        & (second > 0.56 * area_b[j])
        & (cover > 0.56)
        & (primary + second > 0.65 * size)
        & (np.maximum(area_b[j], area_b[k]) < 0.85 * size)
    )
    branches = {p: (j[p], k[p]) for p in np.flatnonzero(split)}
    return best, branches, cover, dice[i, best]


def inradii(m):
    core = np.ones_like(m, dtype=np.uint8)
    core[1:] &= m[1:] == m[:-1]
    core[:, 1:] &= m[:, 1:] == m[:, :-1]
    distances = cv2.distanceTransform(core, cv2.DIST_L2, 5)
    radii = np.zeros(m.max() + 1)
    np.maximum.at(radii, m, distances)
    return radii


def follow(start, links, areas, radii):
    def onward(i, t):
        for successor, *_ in links[t:]:
            i = successor[i]
        return i

    cell = start
    history = []
    events = []
    scale = np.median(areas[0][1:])
    for t, (successor, branches, cover, dice) in enumerate(links, 1):
        size = areas[t - 1][cell]
        history.append(size)
        if t <= len(links) - 4:
            # The dark basin is lost before the contracting rim closes. Look
            # for shrinkage followed by absorption into a much larger face.
            if (
                t >= 3
                and size < 460
                and size < 0.81 * max(history[-7:])
                and cover[cell] < 0.29
                and areas[t][successor[cell]] > 1.65 * size
                and size < 0.88 * np.median(history[-8:])
            ):
                score = (1 - cover[cell]) * (1 - size / 1400)
                events.append((score, "extruded", min(t + 3, len(links) - 4), []))
            if cell in branches and size > max(860, 1.75 * scale):
                pair = branches[cell]
                tips = [onward(i, t) for i in pair]
                # Mitotic rounding expands the apical footprint. Prefer a
                # balanced, persistent bifurcation near its maximum size.
                a, b = areas[t][list(pair)]
                # Reject one-frame mergers: a rounded mother has a broad
                # interior, unlike two basins joined through a weak rim.
                if (
                    tips[0] != tips[1]
                    and min(a, b) > 0.30 * scale
                    and radii[t - 1][cell] ** 2 > 0.16 * size
                ):
                    score = size / 2000 * (1 + min(a, b) / max(a, b))
                    events.append((score, "divided", min(t + 1, len(links) - 4), tips))
        cell = successor[cell]
    if events:
        return max(events)[1:]
    return "survivor", None, [cell]


def interior(labels, i):
    distance = cv2.distanceTransform((labels == i).astype(np.uint8), cv2.DIST_L2, 5)
    return list(cv2.minMaxLoc(distance)[3])


def contacts(labels, ids):
    n = labels.max() + 1
    edges = np.zeros((n, n), dtype=np.int32)
    for image in (labels, labels.T):
        a, b = image[:-1], image[1:]
        cut = a != b
        np.add.at(edges, (a[cut], b[cut]), 1)
    edges = edges + edges.T
    return sorted((a, b) for a, b in itertools.combinations(sorted(ids), 2) if edges[ids[a], ids[b]] >= 6)


def track(frames, snap, a, seeds):
    terminal = segment(snap)
    labels = [segment(f) for f in frames]
    labels.append(align(terminal.astype("f"), a, cv2.INTER_NEAREST).astype("i"))
    movie = [*frames, align(snap, a)]
    links = [
        link(labels[i - 1], labels[i], movie[i - 1], movie[i], (0, 0) if i == len(frames) else None)
        for i in range(1, len(movie))
    ]
    areas = [np.bincount(l.ravel()) for l in labels]
    initial, final, cells = {}, {}, {}
    radii = [inradii(m) for m in labels]
    for seed, (x, y) in seeds.items():
        i = labels[0][y, x]
        fate, t, tips = follow(i, links, areas, radii)
        cell = cells[seed] = {"fate": fate}
        if fate == "survivor":
            initial[seed], final[seed] = i, tips[0]
            cell["point"] = interior(terminal, tips[0])
        elif fate == "divided":
            cell.update(division_frame=t, daughters=[interior(terminal, j) for j in tips])
        else:
            cell["extrusion_frame"] = t
    first = set(contacts(labels[0], initial))
    last = set(contacts(terminal, final))
    return {
        "cells": cells,
        "final_adjacencies": sorted(last),
        "lost_adjacencies": sorted(first - last),
        "gained_adjacencies": sorted(last - first),
    }


def change(before, after):
    # Measure both shape dissimilarity and the loss of persistent interfaces
    # within a disk not clipped by reorientation.
    a, b = segment(before), segment(after)
    flow = cv2.calcOpticalFlowFarneback(before, after, None, 0.5, 3, 27, 3, 5, 1.2, 0)
    warped = cv2.remap(b.astype("f"), GRID + flow, None, cv2.INTER_NEAREST).astype("i")
    disk = ((GRID - 191.5) ** 2).sum(2) < 143**2
    n = b.max() + 1
    overlap = np.bincount((a[disk] * n + warped[disk]), minlength=(a.max() + 1) * n).reshape(-1, n)
    purity = (overlap.max(0).sum() + overlap.max(1).sum()) / (2 * overlap.sum())
    matched = overlap.argmax(1)
    valid = (overlap.max(1) > 130) & (overlap.argmax(0)[matched] == np.arange(len(matched)))
    ids = {i: i for i in np.flatnonzero(valid)}
    first = set(contacts(a, ids))
    last = set(contacts(b, {i: matched[i] for i in ids}))
    topo = len(first ^ last) / max(1, len(first | last))
    motion = np.median(np.linalg.norm(flow[disk], axis=1))
    return np.array([1 - purity + 0.35 * topo, motion])


def expected_change(frames):
    # Estimate the field-specific rate over a comparable visible interval.
    # Remove camera motion with a robust similarity fitted to composed flow.
    acc = np.zeros_like(GRID)
    for before, after in zip(frames[-12:-1], frames[-11:]):
        v = cv2.calcOpticalFlowFarneback(before, after, None, 0.5, 2, 25, 3, 5, 1.2, 0)
        acc += cv2.remap(v, GRID + acc, None, cv2.INTER_LINEAR)
    x = GRID[50:-50:5, 50:-50:5].reshape(-1, 2)
    y = x + acc[50:-50:5, 50:-50:5].reshape(-1, 2)
    a = cv2.estimateAffinePartial2D(x, y, method=cv2.LMEDS)[0]
    return change(frames[-12], align(frames[-1], a))


def choose(movie, options, pool):
    scores = []
    for _, mirror, angle, scale, name in options:
        snap = pool[name][0]
        angle, a = refine(movie[-1], snap, mirror, angle, scale)
        loss = change(movie[-1], align(snap, a))
        scores.append((loss, name, mirror, angle, a))
    # With both early and late foils the middle stage is the only possible
    # target. With one foil use the movie's measured rate of tissue change.
    if len(scores) == 3:
        return sorted(scores, key=lambda opt: opt[0][0])[1]
    # Average three overlapping intervals to reduce single-frame noise.
    reference = np.mean(
        [expected_change(movie[:end]) for end in range(len(movie) - 2, len(movie) + 1)], axis=0
    )
    # Compare ratios symmetrically. Downweight the shape term because
    # segmentation is noisier at the bleached end of a movie than in a still.
    return min(scores, key=lambda opt: abs(np.log(opt[0] / reference)) @ [2.0, 3.0])


def solve(assets, single=False, correlation=False, single_tracking=False):
    seeds = json.loads((assets / "seeds.json").read_text())
    pool = pool_images(sorted(assets.glob("snap_*.png")))

    def prepare(clip):
        images = read_movie(assets / (clip + ".mp4"))
        frames = [display(normalize(f, 1.25)) for f in images] if single else restore(images)
        return frames, candidates(frames[-1], pool)

    with ThreadPoolExecutor(4) as workers:
        data = dict(zip(seeds, workers.map(prepare, seeds)))
        groups = {clip: [] for clip in seeds}
        # Every snapshot, including the foils, belongs to one sampled field.
        for name in pool:
            option, owner = max(
                (opt, clip) for clip, (_, opts) in data.items() for opt in opts if opt[-1] == name
            )
            groups[owner].append(option)

        def process(clip):
            frames, options = data[clip]
            if correlation:
                _, mirror, angle, scale, name = options[0]
                angle, a = refine(frames[-1], pool[name][0], mirror, angle, scale)
            else:
                _, name, mirror, angle, a = choose(frames, groups[clip], pool)
            if single_tracking:
                frames = [display(normalize(f, 1.25)) for f in read_movie(assets / (clip + ".mp4"))]
            result = track(frames, pool[name][0], a, seeds[clip])
            return dict(snapshot=name, mirrored=mirror, rotation_deg=angle, **result)

        return dict(zip(seeds, workers.map(process, seeds)))


if __name__ == "__main__":
    cv2.setNumThreads(1)
    workspace = Path(sys.argv[1])
    answer = solve(workspace / "assets")
    (workspace / "answer.json").write_text(json.dumps(answer, indent=2) + "\n")
