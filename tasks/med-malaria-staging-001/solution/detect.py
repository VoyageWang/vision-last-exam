"""Deterministic smear reader. Scale constants are in delivered pixels."""
import json
from pathlib import Path

import cv2
import numpy as np


def blur(a, sigma):
    return cv2.GaussianBlur(a, (0, 0), sigma)


def clusters(mask, radius=15):
    # Join separate staining islands within one cell, but measure original pixels.
    width = 2*radius + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (width, width))
    expanded = cv2.dilate(mask.astype('uint8'), kernel)
    _, labels, boxes, _ = cv2.connectedComponentsWithStats(expanded)
    for k, (l, t, w, h, _) in enumerate(boxes[1:], 1):
        region = np.s_[t:t+h, l:l+w]
        y, x = np.where(mask[region] & (labels[region] == k))
        if len(x) >= 100:
            yield x+l, y+t


def hit(x, y, label):
    return dict(x=float(x), y=float(y), stage=label)


def warm_fields(r, g, b):
    # Separate thin, pigment-bearing crescents from platelets and lobulated WBCs.
    contrast = blur(g, 7) - blur(g, 1)
    blue = blur(b-g, 2)
    for x, y in clusters(blue > 5):
        if len(x) < 800:
            continue
        short, long = np.linalg.eigvalsh(np.cov(x, y))
        if long > 4*short and (contrast[y, x] > 25).sum() > 25:
            yield hit(x.mean(), y.mean(), 'gametocyte')

    # A chromatin point needs a surrounding red disc, not just a blue peak.
    red = blur(r-g, 4)
    enclosed = cv2.blur(red, (45, 45))
    peak = contrast == cv2.dilate(contrast, np.ones((25, 25), 'uint8'))
    y, x = np.where(peak & (contrast > 35) & (b-g > 8) & (enclosed > 27))
    for u, v in zip(x, y):
        # Recenter an eccentric inclusion using the surrounding red disc.
        yy, xx = np.ogrid[:red.shape[0], :red.shape[1]]
        for _ in range(3):
            window = (xx-u)**2 + (yy-v)**2 <= 36**2
            rows, cols = np.where(window & (red > 30))
            if len(cols):
                u, v = cols.mean(), rows.mean()
        yield hit(u, v, 'ring')


def coral_fields(r, g, b):
    # A fine arc with a compact chromatin dot depresses red locally.
    signal = blur(r, 11) - blur(r, 1.8)
    for x, y in clusters(signal > 19, radius=11):
        if len(x) > 600 or signal[y, x].max() < 40:
            continue
        # Reject point-like platelets and broad leukocyte aggregates.
        spread = x.std() + y.std()
        if 11 < spread < 35 and (b[y, x]-g[y, x]).max() > 7:
            yield hit(x.mean(), y.mean(), 'ring')


def cool_fields(r, g, b):
    stain = blur(r-g, 1.8)
    blue = blur(b-g, 2)
    cut = max(9, np.percentile(stain, 90)+8)
    dark = blur(g, 10) - blur(g, 2)
    peaks = (dark == cv2.dilate(dark, np.ones((13, 13), 'uint8'))) & (dark > 18)
    for x, y in clusters((stain > cut) & (blue > 20), radius=6):
        u, v = int(x.mean()), int(y.mean())
        region = np.s_[max(0, v-34):v+35, max(0, u-34):u+35]
        patch = g[region]
        dense = (patch < 20).sum()
        # Uniform dark nuclei, pallor rims and extracellular stain.
        if dense > 3000 or patch.mean() > 175 or len(x) < 120:
            continue
        if len(x) >= 1200 or (dense > 350 and np.ptp(x)+np.ptp(y)>130):
            if dense < 30 or (dense < 150 and (patch > 180).sum() > 1600):
                continue
            divided = dense > 1400 and len(x) > 4000 and peaks[region].sum() >= 4
            yield hit(x.mean(), y.mean(), 'schizont' if divided else 'trophozoite')
        elif dense < 150 and stain[y, x].max() >= 24 and patch.min() < 50:
            # Without a dark core require a high-contrast spot inside a pale host.
            pale_host = (patch.mean() > 120 and
                         dark[y, x].max() > 50 and
                         (patch > 180).sum() < 1000)
            if not dense and not pale_host:
                continue
            # Shift a peripheral dot inward along the visible cell body.
            yy, xx = np.ogrid[-v:g.shape[0]-v, -u:g.shape[1]-u]
            rows, cols = np.where((g < 170) & (blue > 18) & (yy*yy+xx*xx < 2500))
            if len(rows) > 1500:
                yield hit(u + 1.4*(cols.mean()-u), v + 1.4*(rows.mean()-v), 'ring')


def solve(folder):
    result = {}
    for path in sorted(folder.glob('smear_*.png')):
        b, g, r = cv2.split(cv2.imread(str(path)).astype('float32'))
        tone = np.median(r-b)
        reader = coral_fields if tone > 60 else warm_fields if tone > 10 else cool_fields
        result[path.name] = list(reader(r, g, b))
    return result


if __name__ == '__main__':
    root = Path('/workspace')
    (root/'answer.json').write_text(json.dumps(solve(root/'assets')))
