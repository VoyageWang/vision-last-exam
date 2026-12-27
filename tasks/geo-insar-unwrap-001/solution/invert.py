"""Blind affine registration, atmospheric calibration and block-wise inversion."""
import itertools
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage as ndi, sparse
from scipy.sparse import csgraph

cv2.setNumThreads(1)
cv2.setRNGSeed(19)
TAU = 2*np.pi
CENTER = 191.5
Y, X = np.indices((384, 384), dtype=float)
GRID = np.stack([X-CENTER, Y-CENTER]).reshape(2, -1)
WAVES = {'C': 55.46576, 'S': 96.400, 'L': 236.057}


def blur(x, sigma):
    return cv2.GaussianBlur(x, (0, 0), sigma)


def sample(x, xy):
    return cv2.remap(x, *xy.astype('f'), cv2.INTER_LINEAR)


def features(q, scale):
    detector = cv2.SIFT_create(nfeatures=1800, contrastThreshold=.018)
    image = np.clip(.5 + 2*(blur(q, scale) - blur(q, 4)), 0, 1)
    key, d = detector.detectAndCompute((255*image).astype('uint8'), None)
    return np.array([k.pt for k in key], 'f') - CENTER, d


def texture(q, sigma):
    return blur(q, sigma) - blur(q, 5.)


def refine(src, dst, matrix):
    # Linearize six affine parameters on the source grid at two spatial scales.
    z = np.array([X[::2, ::2].ravel()-CENTER, Y[::2, ::2].ravel()-CENTER, np.ones(192**2)])
    good = (cv2.erode(src, np.ones((11, 11), 'uint8'))[::2, ::2] > .06).ravel()
    for sigma, count in [(1.9, 7), (.95, 8)]:
        f = texture(src, sigma)[::2, ::2].ravel()
        target = texture(dst, sigma)
        gy, gx = np.gradient(target)
        for _ in range(count):
            xy = (matrix @ z + CENTER).reshape(2, 192, 192)
            def at(img):
                return sample(img, xy).ravel()
            residual = f - at(target)
            use = good & (at(dst) > .1) & (np.abs(residual) < .17)
            jac = np.vstack([z*at(gx), z*at(gy)])[:, use]
            step = np.linalg.solve(jac @ jac.T, jac @ residual[use])
            matrix += step.reshape(2, 3)
    return matrix


def register(quality, survey):
    primaries = sorted(survey['sites'])
    secondaries = sorted(set(quality) - set(primaries))
    used = set()
    result = {k: [] for k in primaries}
    grid = GRID[:, ::5]
    for scale in (.55, 1.05, .28):
        if len(used) == 2*len(primaries):
            break
        src = {}
        for key in secondaries:
            if key in used:
                continue
            for flip in [False, True]:
                xy, d = features(np.fliplr(quality[key]) if flip else quality[key], scale)
                if flip:
                    xy[:, 0] *= -1
                src[key, flip] = xy, d
        candidates = []
        for scene in primaries:
            if len(result[scene]) == 2:
                continue
            xy, d = features(quality[scene], scale)
            index = cv2.flann_Index(d, dict(algorithm=1, trees=4))
            dst = quality[scene]
            for (key, flip), (points, f) in src.items():
                near, dist = index.knnSearch(f, 2, params=dict(checks=32))
                ranking = np.argsort(dist[:, 0] / dist[:, 1])
                for size in (32, 80):
                    sel = ranking[:size]
                    mat, inliers = cv2.estimateAffine2D(points[sel], xy[near[sel, 0]],
                                                        ransacReprojThreshold=3, maxIters=2500)
                    if mat is None or inliers.sum() < 5:
                        continue
                    sv = np.linalg.svd(mat[:, :2], compute_uv=False)
                    if sv[0] > 1.4 or sv[1] < .64 or max(abs(mat[:, 2])) > 20:
                        continue
                    coords = (mat[:, :2] @ grid + mat[:, 2:] + CENTER)[:, :, None]
                    a = quality[key].ravel()[::5] < .05
                    b = sample(dst, coords).ravel()
                    score = ((b < .05) & (b > 0) & a).sum()/a.sum()
                    if score > .58:
                        candidates.append((score, key, scene, mat))
        for score, key, scene, mat in sorted(candidates, key=lambda c: -c[0]):
            if key in used or len(result[scene]) == 2:
                continue
            mat = refine(quality[key], quality[scene], mat)
            coords = (mat[:, :2] @ grid + mat[:, 2:] + CENTER)[:, :, None]
            a = texture(quality[key], 1.).ravel()[::5]
            b = sample(texture(quality[scene], 1.), coords).ravel()
            mask = (quality[key].ravel()[::5] > .1) & (sample(quality[scene], coords).ravel() > .1)
            if np.corrcoef(a[mask], b[mask])[0, 1] < .38:
                continue
            result[scene].append(dict(id=key, matrix=mat[:, :2].tolist(), shift=mat[:, 2].tolist()))
            used.add(key)
            print('match', scene, key, round(score, 3), flush=True)
    assert len(used) == 2*len(primaries)
    return result


def poly(x, y, h):
    u, v = (x-CENTER)/CENTER, (y-CENTER)/CENTER
    return np.stack([np.ones_like(u), u, v, u*u, u*v, v*v, h])


def window(z, pt, radius=5):
    x, y = pt
    return z[..., y-radius:y+radius+1, x-radius:x+radius+1].mean(axis=(-2, -1))


def unwrap(phase, valid):
    # Build a reliability tree per component on locally multilooked phasors.
    re = blur(np.cos(phase)*valid, 1.05)
    im = blur(np.sin(phase)*valid, 1.05)
    angle = np.arctan2(im, re).ravel()
    strength = np.hypot(re, im).ravel()
    ids = np.arange(phase.size).reshape(phase.shape)
    ids[~valid] = -1
    i = np.r_[ids[:-1].ravel(), ids[:, :-1].ravel()]
    j = np.r_[ids[1:].ravel(), ids[:, 1:].ravel()]
    use = (i >= 0) & (j >= 0)
    i, j = i[use], j[use]
    gradient = (angle[j] - angle[i] + np.pi) % TAU - np.pi
    cost = 2 - np.minimum(strength[i], strength[j]) + .1*gradient**2
    graph = sparse.csr_matrix((cost, (i, j)), shape=(phase.size, phase.size))
    tree = csgraph.minimum_spanning_tree(graph)
    labels, count = ndi.label(valid)
    # Clipping to DEM coverage can leave isolated edge pixels.
    assert count >= 3
    pred = np.arange(phase.size)
    for block in range(1, count+1):
        root = np.flatnonzero(labels == block)[0]
        order, parent = csgraph.breadth_first_order(tree, root, directed=False)
        pred[order[1:]] = parent[order[1:]]
    # Parallel pointer jumping accumulates the integer lifts to the three roots.
    lift = np.rint((angle[pred] - angle)/TAU)
    while True:
        ancestor = pred[pred]
        if np.array_equal(ancestor, pred):
            break
        lift += lift[pred]
        pred = ancestor
    estimate = (angle + lift*TAU).reshape(phase.shape)
    return phase + TAU*np.rint((estimate - phase)/TAU)


def calibrate(p, q, dem, site, look, tr):
    mat = np.array(tr['matrix']) if tr else np.eye(2)
    shift = np.array(tr['shift'])[:, None] if tr else np.zeros((2, 1))
    u, _, vt = np.linalg.svd(mat)
    row = [(u @ vt @ look[:2]) @ site['east'], look[2]]
    x, y = (mat @ GRID + shift + CENTER).reshape(2, *p.shape)
    h = sample(dem, np.array([x, y])) if tr else dem
    valid = q > .04
    inside = valid & (x > 2) & (x < 381) & (y > 2) & (y < 381)
    # Estimate the atmospheric slope from circular differences before integration.
    cross = 0.
    for axis in (0, 1):
        m = np.diff(inside.astype(int), axis=axis) == 0
        m &= (inside[1:] if axis == 0 else inside[:, 1:])
        dh = np.diff(h, axis=axis)[m]
        cross += dh @ np.sin(np.diff(p, axis=axis)[m])
    prior = np.copysign(8.8, cross)
    corrected = p - prior*h
    # Restrict paths to the overlap to avoid a phase step at the DEM boundary.
    field = unwrap(corrected, inside)
    design = poly(x, y, h)
    ref = np.zeros_like(valid)
    for a, b in site['references']:
        ref |= (x-a)**2 + (y-b)**2 <= 12**2
    coef = np.linalg.lstsq(design[:, ref].T, field[ref], rcond=None)[0]
    clean = field - (coef @ design.reshape(7, -1)).reshape(p.shape)
    inv = (np.linalg.inv(mat) @ (GRID-shift) + CENTER).reshape(2, *p.shape)
    mask = sample(cv2.erode(inside.astype('f'), np.ones((9, 9), 'uint8')), inv) > .99
    return sample(clean, inv), row, coef[6]+prior, mask


def band_fit(fields, rows, masks):
    options = []
    for order in ([0, 1, 2], [0, 2, 1]):
        matrix = rows[order]
        n = np.cross(*matrix.T)
        n /= np.linalg.norm(n)
        for band in ['S', 'L']:
            periods = np.array([WAVES['C'], WAVES['C'], WAVES[band]])/2
            weights = n*periods/TAU
            error = np.einsum('i,ijk->jk', weights, fields[order])
            # Within-block spatial variation is invariant under all constant lifts.
            costs = []
            for mask in masks:
                m = ndi.minimum_filter(mask, size=9)
                v = blur(error, 1.8)[m]
                costs.append(np.std(v))
            options.append((np.mean(costs), order, band, periods, matrix, n))
    options.sort(key=lambda z: z[0])
    print('bands', [round(float(v[0]), 3) for v in options], flush=True)
    return options[0][1:]


def resolve(los, matrix, n, periods, pts, measured):
    obs = np.array([window(los, p) for p in pts])
    inv = np.linalg.pinv(matrix)
    # A unit LOS has magnitude bounded by the norm of the displacement.
    ranges = [range(int(np.ceil((-305-d)/p)), int(np.floor((305-d)/p))+1)
              for d, p in zip(obs[0], periods)]
    jumps = np.array(list(itertools.product(*ranges)))*periods
    values = (obs + jumps[:, None]) @ inv.T
    east, up = values.transpose(2, 0, 1)
    ok = (abs(east) <= 142) & (up >= -292) & (up <= 60) & (np.hypot(east, up) <= 302)
    jumps = jumps[ok.all(1)]
    cost = abs(measured + jumps @ n)
    first, second = np.argsort(cost)[:2]
    print('lift', len(cost), round(cost[first], 4), round(cost[second], 4), flush=True)
    return jumps[first]


def solve(assets):
    survey = json.loads((assets / 'survey.json').read_text())
    def read(key, tag):
        return cv2.imread(str(assets / f'{key}_{tag}.png'), -1).astype(float)
    quality = {k: (read(k, 'quality')/65535).astype('f') for k in survey['tiles']}
    matches = register(quality, survey)
    scenes = {}
    for scene, passes in matches.items():
        site = survey['sites'][scene]
        dem = read(scene, 'dem')*(2.4/65535)
        data = []
        for tr in [None, *passes]:
            key = tr['id'] if tr else scene
            p = ((read(key, 'phase')+.5)/65536-.5)*TAU
            look = np.array(survey['tiles'][key]['look'])
            data.append(calibrate(p, quality[key], dem, site, look, tr))
        fields, rows, kappas, valid = map(np.array, zip(*data))
        common = valid.all(0)
        labels = ndi.label(quality[scene] > .04)[0]
        points = site['targets']
        seeds = [site['references'][0], points[0], points[2]]
        masks = [common & (labels == labels[y, x]) for x, y in seeds]
        order, band, periods, matrix, n = band_fit(fields, rows, masks)
        los = fields[order]*periods[:, None, None]/TAU
        # Joint null-space regression: a shared residual surface plus two independent intercepts.
        design = poly(X, Y, dem)
        z = np.vstack([design[:, common], masks[1][common], masks[2][common]])
        null = n @ los[:, common]
        coef = np.linalg.lstsq(z.T, null, rcond=None)[0]
        for _ in range(2):
            residual = null - coef @ z
            good = np.abs(residual) < 3.8*np.median(np.abs(residual))/.6745
            coef = np.linalg.lstsq(z[:, good].T, null[good], rcond=None)[0]
        # Phase noise is comparable across bands; weight LOS by inverse period.
        weighted = matrix / periods[:, None]
        targets = []
        for block in range(2):
            pts = points[2*block:2*block+2]
            lift = resolve(los, matrix, n, periods, pts, coef[7+block])
            for pt in pts:
                observed = window(los, pt) + lift
                east, up = np.linalg.lstsq(weighted, observed/periods, rcond=None)[0]
                d = matrix @ [east, up]
                targets.append(dict(cycles=np.floor(d/periods+.5).astype(int).tolist(),
                                    rad=(TAU*d/periods).tolist(), los_mm=d.tolist(),
                                    east_mm=east, up_mm=up))
        pair = [dict(passes[i-1], band=b) for i, b in zip(order[1:], ['C', band])]
        scenes[scene] = dict(passes=pair, targets=targets, tropo_rad_per_km=kappas[order].tolist())
    rank = sorted(scenes, key=lambda k: min(t['up_mm'] for t in scenes[k]['targets']))
    return dict(scenes=scenes, order=rank)


if __name__ == '__main__':
    workspace = Path(sys.argv[1])
    result = solve(workspace / 'assets')
    (workspace / 'answer.json').write_text(json.dumps(result, allow_nan=False) + '\n')
