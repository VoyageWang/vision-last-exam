"""Blind stereo event tracking and prediction. Only the two manifests and videos are inputs."""

from pathlib import Path
import json
import numpy as np
import cv2

FIELDS = ["Y_mm", "Z_mm", "t_hit_ms"]
cv2.setNumThreads(1)


def extract(video):
    frames = []
    while True:
        ok, image = video.read()
        if not ok:
            break
        frames.append(image)
    video.release()
    return observe(np.array(frames))


def observe(frames):
    result = []
    for f in np.split(frames, 2, axis=2):
        points = []
        for im in f:
            intensity = cv2.add(cv2.extractChannel(im, 0), cv2.extractChannel(im, 2))
            xy = cv2.findNonZero(intensity).reshape(-1, 2)
            x, y = xy.T
            points.append(np.c_[xy, intensity[y, x]])
        result.append(points)
    return result


def limb(anchor, xy, dt, weight):
    p = xy - anchor
    good = (p * p).sum(1) < 10**2
    p = p[good]
    dt = dt[good]
    weight = weight[good]
    center = np.zeros(2)
    v = np.zeros(2)
    radius = 6.6
    for step in range(5):
        diff = p - center - dt[:, None] * v
        length = np.maximum(0.01, np.sqrt((diff * diff).sum(1)))
        normal = diff / length[:, None]
        res = length - radius
        w = weight / (1 + (res / (1.8 if step < 2 else 1.1)) ** 2)
        J = np.column_stack((normal, np.ones(len(p)), normal * dt[:, None]))
        A = J.T * w
        delta = np.linalg.solve(A @ J + np.diag([0.01, 0.01, 0.01, 1.0, 1.0]), A @ res)
        center += delta[:2]
        radius += delta[2]
        v += delta[3:]
    return [*(anchor + center), radius, *v, np.sum(w) / weight.sum()]


def detect(seq, single):
    # Accumulate a short time surface. Search for annuli rather than connected
    # components: two intersecting rims often form a single component.
    yy, xx = np.mgrid[-10:11, -10:11]
    r = np.hypot(xx, yy)
    ring = (np.exp(-0.5 * ((r - 6.5) / 1.45) ** 2) - 0.30 * (r < 4)).astype("f")
    output = []
    for i in range(2, len(seq) - 1, 2):
        window = seq[i - 2 : i + 2]
        x, y, intensity = np.vstack(window).T
        xy = np.column_stack((x, y))
        dt = np.repeat([-3, -1, 1, 3], list(map(len, window)))
        weight = intensity.astype(float) / 100
        mean = np.average(xy, axis=0, weights=weight)
        if single:
            anchors = [np.median(xy, axis=0)]
        else:
            active = intensity > 0
            left, top = xy[active].min(0) - 12
            w, h = xy[active].max(0) - [left, top] + 13
            scene = (
                np.bincount((y - top) * w + (x - left), weights=weight, minlength=w * h)
                .reshape(h, w)
                .astype("f")
            )
            score = cv2.filter2D(
                np.minimum(scene, 1), -1, ring, borderType=cv2.BORDER_CONSTANT
            )
            anchors = []
            for _ in range(3):
                _, value, _, (u, v) = cv2.minMaxLoc(score)
                if value < 16:
                    break
                anchors.append(np.array([u + left, v + top]))
                cv2.circle(score, (u, v), 10, -1, -1)
        candidates = []
        for a in anchors:
            # Recenter on local limb support, independent of accumulator peaks.
            support = xy[((xy - a) ** 2).sum(1) < 12**2]
            a = np.median(support, axis=0)
            candidates.append(limb(a, xy, dt, weight))
        candidates = np.asarray(candidates)
        output.append((i * 2, candidates, mean))
    return output


def pair(obs, single=False):
    return list(zip(*(detect(seq, single) for seq in obs)))


def clean(frames):
    return np.array([[a[0], *a[1][0, :3], *b[1][0, :3]] for a, b in frames])


def poly(t, p, n):
    return np.polynomial.polynomial.polyfit(t, p, n)


def at(t, coef):
    return np.polynomial.polynomial.polyval(t, coef).T


class Rig:
    def __init__(self, refs, tracks):
        self.depth, self.height, self.hit = np.array(
            [[r[k] for k in FIELDS] for r in refs.values()]
        ).T
        self.refs = list(refs)
        marks = []
        for key, tm in zip(refs, self.hit):
            t = tracks[key]
            b = t[abs(t[:, 0] - tm) < 32]
            marks.append(poly(b[:, 0] - tm, b[:, 1:3], 2)[0])
        self.origin = np.mean(marks, 0)
        up = np.linalg.svd(marks - self.origin, full_matrices=False)[2][0]
        up *= np.sign(up[1])
        self.axes = np.array([[up[1], up[0]], [-up[0], up[1]]])
        self.zfit = poly((marks - self.origin) @ up, self.height / self.depth, 1)
        self.focal = abs(1 / self.zfit[1])
        self.bounces = {k: self.bounce(tracks[k]) for k in refs}
        self.contact_rows = [
            self.left(tracks[k][tracks[k][:, 0] < 100, 1:3])[:, 1].max() for k in refs
        ]
        arcs = [tracks[k][tracks[k][:, 0] > self.bounces[k] + 16] for k in refs]
        self.rectify(arcs)
        self.fit_dynamics(arcs)

    def bounce(self, a):
        b = a[a[:, 0] < 100]
        return b[np.argmax(b[:, 1:3] @ self.axes[:, 1]), 0]

    def left(self, a):
        return (a - self.origin) @ self.axes

    def basis(self, p):
        x, y = ((p - self.right_origin) / 100).T
        return np.column_stack((x * 0 + 1, x, y, x * x, x * y, y * y))

    def rectify(self, arcs):
        # Rectify to parallel optical axes. Right lens correction includes
        # second-order terms for the relative radial and projective distortion.
        a = np.vstack(arcs)
        self.right_origin = a[:, 4:6].mean(0)
        l = self.left(a[:, 1:3])
        B = self.basis(a[:, 4:6])
        i = np.repeat(np.arange(len(arcs)), list(map(len, arcs)))
        # In rectified coordinates disparity is baseline*focal/range. Fit
        # both cameras' common gauge with free inverse-range rates per arc,
        # anchoring the 3-D tracks to the observed crossings. Fix the global
        # drift ambiguity with a weak ridge on the six range rates.
        rates = np.eye(len(arcs))[i] * ((a[:, 0] - self.hit[i]) / 400)[:, None]
        M = np.c_[B, 1000 / self.depth[i], rates]
        w = np.ones(len(a))
        prior = np.zeros((len(arcs), M.shape[1]))
        prior[:, 7:] = np.eye(len(arcs)) * 0.8
        for _ in range(5):
            coef = np.linalg.lstsq(
                np.vstack((M * w[:, None], prior)),
                np.r_[l[:, 0] * w, np.zeros(len(arcs))],
                rcond=None,
            )[0]
            row = np.linalg.lstsq(B * w[:, None], l[:, 1] * w, rcond=None)[0]
            w = 1 / np.sqrt(
                1
                + ((l[:, 0] - M @ coef) / 0.25) ** 2
                + ((l[:, 1] - B @ row) / 0.25) ** 2
            )
        self.rect = np.column_stack((coef[:6], row))
        self.fb = 1000 * coef[6]
        self.baseline = self.fb / self.focal
        self.P0 = np.diag([self.focal, self.focal, 1.0]) @ np.eye(3, 4)
        self.P1 = self.P0.copy()
        self.P1[0, 3] = -self.fb
        self.F = np.array([[0, 0, 0], [0, 0, -1], [0, 1, 0.0]])

    def right(self, xy):
        return self.basis(xy) @ self.rect

    def triangulate(self, a):
        l = self.left(a[:, 1:3])
        r = self.right(a[:, 4:6])
        h = cv2.triangulatePoints(self.P0, self.P1, l.T, r.T)
        return (h[:3] / h[3]).T

    def fit_dynamics(self, arcs):
        curvature = []
        for a, tm in zip(arcs, self.hit):
            b = a[a[:, 0] < tm + 18]
            t = (b[:, 0] - 150) / 1000
            curvature.append(poly(t, self.left(b[:, 1:3]), 3)[2:].ravel())
        self.law = poly(self.depth - self.depth.mean(), np.array(curvature), 1)
        features = np.array([self.features(a[a[:, 0] <= 200]) for a in arcs])
        self.scales = [poly(f, self.depth, 1) for f in features.T]
        raw = np.array([self.forecast(a[a[:, 0] <= 200]) for a in arcs])
        self.bias = poly(raw[:, 2], np.c_[self.height, self.hit] - raw[:, 1:], 1)

    def features(self, a):
        b = a[-19:]
        xyz = self.triangulate(b)
        return np.median(xyz[:, 2]), np.median(b[:, 6])

    def forecast(self, a, mode="full"):
        depth, radius = [at(x, s) for x, s in zip(self.features(a), self.scales)]
        depth = 0.82 * depth + 0.18 * radius
        t = (a[:, 0] - 150) / 1000
        p = self.left(a[:, 1:3])
        curve = at(depth - self.depth.mean(), self.law).reshape(2, 2)
        fit = np.vstack(
            (
                poly(t, p - t[:, None] ** 2 * curve[0] - t[:, None] ** 3 * curve[1], 1),
                curve,
            )
        )
        if mode == "linear":
            fit = poly(t, p, 1)
        grid = np.linspace(t.max(), 0.6, 6001)
        tm = grid[np.argmin(abs(at(grid, fit)[:, 0]))]
        return np.array([depth, depth * at(at(tm, fit)[1], self.zfit), 150 + tm * 1000])

    def predict(self, a, mode="full"):
        b = a[a[:, 0] > self.bounce(a) + 16]
        out = self.forecast(b, mode)
        if mode != "linear":
            out[1:] += at(out[2], self.bias)
        return out

    def associate(self, frames, cue):
        # Every left/right combination is a hypothesis. Rectified epipolar
        # distance and reference disparity suppress the stereo ghosts.
        n = len(frames)
        options = np.full((n, 10, 6), np.nan)
        cost = np.full((n, 10), 1e5)
        d0 = self.fb / np.median(self.depth)
        for i, ((_, a, _), (_, b, _)) in enumerate(frames):
            left = self.left(a[:, :2])
            right = self.right(b[:, :2])
            epi = (
                np.c_[left, np.ones(len(a))]
                @ self.F.T
                @ np.c_[right, np.ones(len(b))].T
            )
            disparity = left[:, 0, None] - right[:, 0]
            penalty = (epi / 1.15) ** 2 + ((disparity - d0) / 1.6) ** 2
            for j, (u, v) in enumerate(zip(*np.where(penalty < 25))):
                options[i, j] = np.r_[a[u, :3], b[v, :3]]
                cost[i, j] = penalty[u, v]
        xy = self.left(options[:, :, :2])
        t = np.array([a[0] for a, b in frames])
        start = self.left(np.array(cue))
        table = np.median(self.contact_rows)
        # Enumerate impact times and launch speeds; score a whole trajectory
        # before committing to an identity. Missing detections cost less than
        # switching to a different ball during a merger.
        h, speed = np.meshgrid(np.arange(12, 97, 4), np.arange(0.31, 0.531, 0.025))
        h = h.ravel()
        speed = speed.ravel()
        dt = t[None, :] - h[:, None]
        before = np.minimum(dt, 0)
        after = np.maximum(dt, 0)
        y = table + 0.72 * before - 0.665 * after + 0.00128 * dt**2
        x = (
            start[0]
            - (h[:, None] - 5 + before) * speed[:, None] * 1.44
            - speed[:, None] * after
        )
        paths = np.stack((x, y), axis=2)

        def match(paths, scale):
            dist = np.nansum((paths[:, :, None, :] - xy[None, :, :, :]) ** 2, axis=-1)
            loss = dist / scale**2 + cost
            index = loss.argmin(2)
            val = loss.min(2)
            return index, val

        _, val = match(paths, 3.0)
        # Reject implausible vertical entry positions before refining the beam.
        val[abs(y[:, 0] - start[1]) > 15] = 20
        keep = np.argsort(np.minimum(15, val).sum(1))[:16]
        paths = paths[keep]
        h = h[keep]
        speed = speed[keep]
        for sigma in [2.6, 1.6, 1.0]:
            idx, val = match(paths, sigma)
            for j, bounce in enumerate(h):
                use = (t > bounce + 8) & (val[j] < 15)
                if use.sum() < 6:
                    continue
                p = xy[np.arange(n), idx[j]]
                u = (t - bounce) / 100
                gravity = np.array([0, 12.6])
                fit = poly(u[use], p[use] - u[use, None] ** 2 * gravity, 1)
                post = t > bounce
                paths[j, post] = at(u[post], fit) + gravity * u[post, None] ** 2
        idx, val = match(paths, 1.0)
        j = np.argmin(np.minimum(16, val).sum(1))
        use = val[j] < 13
        return np.column_stack((t, options[np.arange(n), idx[j]]))[use]


def format_answer(pred):
    values = {k: dict(zip(FIELDS, map(float, np.round(v, 3)))) for k, v in pred.items()}
    return {
        "throws": values,
        **{
            key: sorted(values, key=lambda k: values[k][f])
            for key, f in zip(["depth_order", "height_order", "arrival_order"], FIELDS)
        },
    }


def run(assets):
    refs = json.loads((assets / "calibration.json").read_text())
    queries = json.loads((assets / "queries.json").read_text())

    def load(k, single=False):
        return pair(extract(cv2.VideoCapture(str(assets / (k + ".mp4")))), single)

    rig = Rig(refs, {k: clean(load(k, True)) for k in refs})
    return format_answer(
        {k: rig.predict(rig.associate(load(k), cue)) for k, cue in queries.items()}
    )


if __name__ == "__main__":
    root = Path("/workspace")
    (root / "answer.json").write_text(json.dumps(run(root / "assets"), indent=2) + "\n")
