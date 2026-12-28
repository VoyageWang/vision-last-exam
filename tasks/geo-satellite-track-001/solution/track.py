"""Blind regional registration, photometry and seeded tracklet association."""

import itertools
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import linear_sum_assignment

cv2.setNumThreads(1)


def project(m, p):
    q = np.asarray(p) @ m[:, :2].T + m[:, 2]
    return q[..., :2] / q[..., 2:]


def features(image):
    k, d = cv2.SIFT_create(contrastThreshold=0.012).detectAndCompute(image, None)
    return np.float32([p.pt for p in k]), d


def catalog(path):
    # Reverse photographic polarity before computing gradient descriptors.
    image = 255 - cv2.imread(str(path), 0)
    pts, d = features(image)
    return image, pts, d


def index(descriptors):
    matcher = cv2.FlannBasedMatcher({"algorithm": 1, "trees": 3}, {"checks": 40})
    matcher.add(descriptors)
    matcher.train()
    return matcher


def match(d, matcher):
    return [a for a, b in matcher.knnMatch(d, k=2) if a.distance < 0.78 * b.distance]


def identify(maps, image):
    names = list(maps)
    matcher = index([maps[n][2] for n in names])
    votes = []
    for flip in [False, True]:
        _k, d = features(cv2.flip(image, 1) if flip else image)
        pairs = match(d, matcher)
        for i, name in enumerate(names):
            votes.append((sum(a.imgIdx == i for a in pairs), name, flip))
    _, name, flip = max(votes)
    return name, flip


def highpass(image, sigma):
    a = image.astype("f")
    return a - cv2.GaussianBlur(a, (0, 0), sigma)


def refine(ref, frame, H, iterations):
    # Direct alignment in local contrast space. Compute the Jacobian on the
    # survey side; suppress moving objects and uncorrelated cloud texture.
    h, w = frame.shape
    f = highpass(frame, 3.5)
    mask = cv2.GaussianBlur(frame, (0, 0), 4) < 187
    y, x = np.nonzero(mask[3:-3:3, 3:-3:3])
    x = x * 3 + 3
    y = y * 3 + 3
    if len(x) < 500:
        return H
    ix = (x - w / 2) / 128
    iy = (y - h / 2) / 128
    N = np.array([[128, 0, w / 2], [0, 128, h / 2], [0, 0, 1.0]])
    for it in range(iterations):
        view = cv2.warpPerspective(
            ref, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
        )
        r = highpass(view, 3.5)
        k = (25, 25)
        gain = np.clip(
            cv2.boxFilter(f * r, -1, k) / (10 + cv2.boxFilter(r * r, -1, k)), 0.06, 1.65
        )[y, x]
        err = f[y, x] - gain * r[y, x]
        wc = 1 / (1 + (err / (7 if it == 0 else 4)) ** 2)
        gx = cv2.Sobel(r, cv2.CV_32F, 1, 0, scale=0.125)[y, x] * gain
        gy = cv2.Sobel(r, cv2.CV_32F, 0, 1, scale=0.125)[y, x] * gain
        div = -(gx * ix + gy * iy)
        J = np.column_stack([gx * ix, gx * iy, gx, gy * ix, gy * iy, gy, div * ix, div * iy])
        W = J.T * wc
        d = np.linalg.solve(W @ J + np.eye(8) * 100, W @ err)
        if np.max(abs(d)) > 4:
            break
        H = N @ np.linalg.inv(np.eye(3) + np.r_[d / 128, 0].reshape(3, 3)) @ np.linalg.inv(N) @ H
        if np.max(abs(d)) < 0.016:
            break
    return H


def propagate(frames, poses, t, H):
    # Track local structure from the nearest registered frame, using the
    # time spline to initialize flow. Clouds need not move with the ground.
    prev = min(poses, key=lambda j: abs(t - j))
    if abs(t - prev) > 3:
        return H
    a, b = frames[prev], frames[t]
    mask = np.uint8(a < 180) * 255
    x = cv2.goodFeaturesToTrack(a, 300, 0.01, 7, mask=mask)
    if x is None or len(x) < 24:
        return H
    ground = project(np.linalg.inv(poses[prev]), x[:, 0])
    y = project(H, ground)
    flow, ok, err = cv2.calcOpticalFlowPyrLK(
        a,
        b,
        x,
        np.float32(y[:, None, :]),
        winSize=(15, 15),
        maxLevel=1,
        flags=cv2.OPTFLOW_USE_INITIAL_FLOW,
    )
    valid = (ok[:, 0] > 0) & (np.linalg.norm(flow[:, 0] - y, axis=1) < 2) & (err[:, 0] < 22)
    if valid.sum() < 20:
        return H
    # A robust translation corrects the dominant short-term pointing error;
    # the following gradient update refines all eight projective parameters.
    dx, dy = np.median((flow[:, 0] - y)[valid], axis=0)
    return np.array([[1, 0, dx], [0, 1, dy], [0, 0, 1]]) @ H


def align(frames, region, flip, maps, epochs):
    ref, pts, des = maps[region]
    matcher = index([des])
    h, w = frames[0].shape
    grid = np.float32(
        [[x, y] for x in (w * 0.2, w * 0.5, w * 0.8) for y in (h * 0.2, h * 0.5, h * 0.8)]
    )
    anchors = {}
    for t in range(0, len(frames), 3):
        frame = frames[t]
        if np.mean(frame < 185) < 0.54:
            continue
        k, d = features(cv2.flip(frame, 1) if flip else frame)
        if flip:
            k[:, 0] = w - 1 - k[:, 0]
        pairs = match(d, matcher)
        if len(pairs) < 40:
            continue
        x = pts[[p.trainIdx for p in pairs]]
        y = k[[p.queryIdx for p in pairs]]
        P, mask = cv2.findHomography(x, y, cv2.RANSAC, 2)
        if P is None or mask.sum() < 40:
            continue
        anchors[t] = refine(ref, frame, P, 5)
    # Smoothly transport a lattice between good absolute fixes; refine
    # against surviving structure even where no SIFT fit is possible.
    curve = CubicSpline(list(anchors), [project(np.linalg.inv(P), grid) for P in anchors.values()])
    poses = {}
    for t, frame in enumerate(frames):
        if min(abs(t - e) for e in epochs) > 10:
            continue
        if t in anchors:
            poses[t] = anchors[t]
            continue
        if np.mean(frame < 185) < 0.16:
            continue
        P = cv2.findHomography(curve(t), grid, 0)[0]
        if min(abs(t - j) for j in anchors) > 1:
            P = propagate(frames, poses, t, P)
        poses[t] = refine(ref, frame, P, 5 if t in epochs else 3)
    return poses


def background(frames, poses, origin, size, ref):
    u, v = origin
    T = np.array([[1, 0, u], [0, 1, v], [0, 0, 1]])
    # Restore moving-object contaminated / low-support background pixels with
    # a structural prior. Transfer only local detail, not absolute map levels.
    prior = highpass(ref, 6)[v : v + size[1], u : u + size[0]]
    k = (27, 27)
    power = cv2.boxFilter(prior * prior, -1, k)
    stack = []
    filtered = []
    for t, H in poses.items():
        a = cv2.warpPerspective(
            frames[t], H @ T, size, flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP
        )
        low = cv2.GaussianBlur(a, (0, 0), 5.0)
        f = highpass(a, 6)
        scale = np.clip(cv2.boxFilter(f * prior, -1, k) / (2 + power), 0.15, 1.7)
        hp = f / scale
        hp[(low > 224) | (low < 40)] = 0
        filtered.append(hp)
        stack.append(a)
    median = np.median(np.stack(filtered)[::2], axis=0)
    bg = prior + np.clip(median - prior, -6, 6) * 0.65
    ans = {}
    for (t, H), a in zip(poses.items(), stack):
        f = highpass(a, 6)
        k = (23, 23)
        gain = np.clip(
            cv2.boxFilter(f * bg, -1, k) / (2 + cv2.boxFilter(bg * bg, -1, k)), 0.12, 1.8
        )
        good = 1 / (1 + ((f - gain * bg) / 6) ** 2)
        gain = np.clip(
            cv2.boxFilter(f * bg * good, -1, k) / (1 + cv2.boxFilter(bg * bg * good, -1, k)),
            0.12,
            1.8,
        )
        diff = f - gain * bg
        low = cv2.GaussianBlur(a, (0, 0), 3)
        diff[(low > 226) | (cv2.erode(a, np.ones((13, 13), "uint8")) == 0)] = 0
        ans[t] = diff
    return ans


def register(assets, name, case, maps):
    cv2.setRNGSeed(12)
    cap = cv2.VideoCapture(str(assets / (name + ".mp4")))
    epochs = [0] + case["query_frames"]
    frames = []
    for t in range(epochs[-1] + 1):
        ok, f = cap.read()
        if not ok:
            raise ValueError(name)
        frames.append(f[:, :, 0].copy())
    cap.release()
    region, flip = identify(maps, frames[0])
    poses = align(frames, region, flip, maps, epochs)
    seeds = project(np.linalg.inv(poses[0]), list(case["seeds"].values()))
    h, w = frames[0].shape
    bounds = np.vstack(
        [
            project(np.linalg.inv(H), [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1]])
            for H in poses.values()
        ]
    )
    origin = np.maximum(0, np.floor(np.maximum(bounds.min(0), seeds.min(0) - 157)).astype(int))
    size = tuple(
        np.minimum(
            maps[region][0].shape[::-1],
            np.ceil(np.minimum(bounds.max(0), seeds.max(0) + 157)).astype(int),
        )
        - origin
    )
    diff = background(frames, poses, origin, size, maps[region][0])
    spots = {t: detect(f, origin) for t, f in diff.items()}
    return region, int(flip), poses, spots


Y, X = np.mgrid[-6:7, -6:7]


def detect(diff, origin):
    smooth = cv2.GaussianBlur(diff, (0, 0), 1.05)
    y, x = np.where((smooth > 4.6) & (smooth == cv2.dilate(smooth, np.ones((5, 5), np.uint8))))
    ok = (x >= 6) & (y >= 6) & (x < diff.shape[1] - 6) & (y < diff.shape[0] - 6)
    x = x[ok]
    y = y[ok]
    patch = diff[y[:, None, None] + Y, x[:, None, None] + X]
    u = v = 0
    for _ in range(3):
        inside = (X - u) ** 2 + (Y - v) ** 2 < 4.5**2
        peak = (inside * patch).max((1, 2), keepdims=True)
        weight = inside * np.maximum(patch - 0.4 * peak, 0)
        total = weight.sum((1, 2), keepdims=True) + 1e-9
        u = (weight * X).sum((1, 2), keepdims=True) / total
        v = (weight * Y).sum((1, 2), keepdims=True) / total
    return np.column_stack([x + u.ravel() + origin[0], y + v.ravel() + origin[1], smooth[y, x]])


def segment(t, pt, spots):
    obs = {t: pt}
    for sign in (-1, 1):
        last = t
        velocity = np.zeros(2)
        for dt in range(1, 10):
            i = t + sign * dt
            if i not in spots or not len(spots[i]):
                continue
            z = spots[i]
            p = obs[last][:2] + velocity * (i - last)
            cost = ((z[:, :2] - p) ** 2).sum(1) + (2.8 * np.log(z[:, 2] / pt[2])) ** 2
            j = cost.argmin()
            if cost[j] > (4.1 if last == t else 3.2) ** 2:
                continue
            obs[i] = z[j]
            velocity = (z[j, :2] - pt[:2]) / (i - t)
            last = i
    ts = np.array(list(obs)) - t
    values = np.array(list(obs.values()))
    lum = np.median(values[:, 2])
    vel, center = np.linalg.lstsq(np.c_[ts, np.ones(len(ts))], values[:, :2], rcond=None)[0]
    return pt[:2], vel, lum, len(ts), center


def association_cost(path, c, dt, prev, epochs):
    p, u, lum, n, a = path[-1]
    q, v, b, m, r = c
    # Fall back to the supported endpoint if the other velocity
    # estimate has fewer than four time samples.
    if m < 4:
        v = u
    elif n < 4:
        u = v
    error = np.linalg.norm(r - a - dt * (u + v) * 0.5)
    dv = np.linalg.norm(v - u)
    # A very short or fragmented tracklet can have a plausible but
    # spurious velocity. Check it against the preceding ground chord.
    prior = 0.0
    if len(path) > 1:
        prev_dt = prev - epochs[len(path) - 2]
        prior = np.linalg.norm(q - p - dt * (p - path[-2][0]) / prev_dt)
    return (
        (error / (0.85 + 0.085 * dt)) ** 2
        + (dv / (0.3 + 0.009 * dt)) ** 2
        + (np.log(lum / b) / 0.45) ** 2
        + (prior / (2 + 0.24 * dt)) ** 2
        + max(0, 7 - m) * 1.25
    )


def associate(epochs, seeds, spots):
    paths = []
    for seed in seeds:
        pt = min(spots[0], key=lambda q: np.linalg.norm(q[:2] - seed))
        paths.append([segment(0, pt, spots)])
    # Endpoint velocities approximate the integral of a changing velocity over
    # each gap. Assign all incoming tracks jointly to distinct outgoing peaks.
    for prev, t in itertools.pairwise(epochs):
        dt = t - prev
        last = np.stack([path[-1][0] for path in paths])
        # Spatial gate in ground pixels. Keep every reachable candidate,
        # including adjacent lanes and both signs of longitudinal motion.
        possible = spots[t]
        dist = np.linalg.norm(possible[:, None, :2] - last, axis=2)
        possible = possible[dist.min(1) < 1.7 * dt + 5]
        cand = [segment(t, z, spots) for z in possible]

        rows, cols = linear_sum_assignment(
            [[association_cost(path, c, dt, prev, epochs) for c in cand] for path in paths]
        )
        for i, j in zip(rows, cols):
            paths[i].append(cand[j])
    return np.array([[seed] + [a[0] for a in path[1:]] for seed, path in zip(seeds, paths)])


def solve(case, maps, region, flip, poses, spots):
    labels = list(case["seeds"])
    epochs = [0] + case["query_frames"]
    seeds = project(np.linalg.inv(poses[0]), list(case["seeds"].values()))
    ground = associate(epochs, seeds, spots)
    tracks = {}
    gsd = maps[region]["gsd_m_per_px"]
    for label, coords in zip(labels, ground):
        xy = [project(poses[t], p).tolist() for t, p in zip(epochs[1:], coords[1:])]
        path = np.linalg.norm(np.diff(coords, axis=0), axis=1).sum() * gsd
        net = np.linalg.norm(coords[-1] - coords[0]) * gsd
        d = coords[-1] - coords[1]
        tracks[label] = {
            "xy": xy,
            "path_m": path,
            "net_m": net,
            "heading_deg": math.degrees(math.atan2(d[0], -d[1])) % 360,
        }
    _, closest = min(
        (
            np.linalg.norm(ground[i, 1:] - ground[j, 1:], axis=1).min(),
            sorted([labels[i], labels[j]]),
        )
        for i, j in itertools.combinations(range(len(labels)), 2)
    )
    return {"region_id": region, "mirrored": flip, "closest": closest, "tracks": tracks}


def main(root):
    assets = root / "assets"
    data = json.loads((assets / "survey.json").read_text())
    regions = data["regions"]
    clips = data["clips"]
    maps = {r: catalog(assets / (r + ".png")) for r in regions}

    def run(name):
        case = clips[name]
        return solve(case, regions, *register(assets, name, case, maps))

    with ThreadPoolExecutor(4) as pool:
        answers = dict(zip(clips, pool.map(run, clips)))
    speeds = {r: {} for r in regions}
    for name, ans in answers.items():
        for label, row in ans["tracks"].items():
            speeds[ans["region_id"]][label] = row["path_m"] / (
                clips[name]["query_frames"][-1] * clips[name]["seconds_per_frame"]
            )
    ranking = {r: sorted(s, key=s.get, reverse=True) for r, s in speeds.items() if s}
    (root / "answer.json").write_text(
        json.dumps({"clips": answers, "fastest_first_by_region": ranking}) + "\n"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
