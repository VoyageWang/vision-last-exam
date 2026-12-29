"""Build anonymous fields, reference coordinates and the morphology atlas."""
from pathlib import Path
import json
import sys
import cv2
import numpy as np

TASK = Path(__file__).resolve().parents[1]
RAW = Path(sys.argv[1]).resolve()
ASSETS = TASK / 'environment/assets'
W, H = 1440, 900
STEMS = ['00762','00842','00830','00794','00798','00801','00815','00797',
         '00766','00749','00829','00813','00723','00785','00822']
NAMES = ['Platymonas', 'Chlorella', 'Dunaliella salina', 'Effrenium',
         'Porphyridium', 'Haematococcus']


def read_gt(stem):
    rows = []
    for line in open(RAW / f'algae/test/test/labels/{stem}.txt').read().splitlines():
        if not line.strip():
            continue
        c, x, y, w, h = line.split()
        rows.append((int(c), float(x) * 1920, float(y) * 1200))
    return rows


def d4(img, pts, k, flip):
    """Apply counter-clockwise quarter turns then horizontal reflection."""
    h, w = img.shape[:2]
    pts = np.asarray(pts, dtype=float).copy()
    for _ in range(k):
        img = np.rot90(img, 1)
        # rot90 CCW: new (row, col) = (w-1-col, row); x'=y, y'=w-1-x
        x, y = pts[:, 0].copy(), pts[:, 1].copy()
        pts[:, 0] = y
        pts[:, 1] = w - 1 - x
        h, w = w, h
    if flip:
        img = img[:, ::-1]
        pts[:, 0] = w - 1 - pts[:, 0]
    return np.ascontiguousarray(img), pts


def build_fields(seed=20261228, order_seed=20261229):
    ASSETS.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    items = []
    mind = 1e9
    for stem in STEMS:
        im = cv2.imread(str(RAW / f'algae/test/test/images/{stem}.jpg'))
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
        gt = read_gt(stem)
        pts = np.array([[x * W / 1920, y * H / 1200] for _, x, y in gt])
        k = int(rng.integers(4))
        flip = bool(rng.integers(2))
        out, tp = d4(im, pts, k, flip)
        ok, buf = cv2.imencode('.png', out, [cv2.IMWRITE_PNG_COMPRESSION, 9])
        assert ok
        entries = [dict(x=round(float(x), 2), y=round(float(y), 2),
                        **{'class': NAMES[c]}) for (c, _, _), (x, y) in zip(gt, tp)]
        d = np.linalg.norm(tp[:, None] - tp[None], axis=2)
        np.fill_diagonal(d, 1e9)
        mind = min(mind, float(d.min()))
        items.append((stem, out.shape, len(gt), k, flip, buf.tobytes(), entries))

    perm = np.random.default_rng(order_seed).permutation(len(items)).tolist()
    ref = {}
    for i, j in enumerate(perm, 1):
        stem, shape, cnt, k, flip, png_bytes, entries = items[j]
        name = f'field_{i:02d}.png'
        (ASSETS / name).write_bytes(png_bytes)
        ref[name] = entries
        print(name, stem, shape, cnt, 'k', k, 'flip', flip)
    (TASK / 'tests').mkdir(exist_ok=True)
    (TASK / 'tests/reference.json').write_text(json.dumps(ref, indent=1) + '\n')
    print('min center distance', round(mind, 1))
    return ref


def build_atlas():
    """Two clear examples per class from images not used for scoring."""
    rng = np.random.default_rng(77)
    tile_w, tile_h = 240, 160
    rows = []
    used = set(STEMS)
    for c in range(6):
        pool = []
        for f in sorted((RAW / 'algae/test/test/labels').glob('*.txt')):
            if f.stem in used:
                continue
            for line in open(f).read().splitlines():
                if not line.strip():
                    continue
                cc, x, y, w, h = line.split()
                if int(cc) != c:
                    continue
                a = float(w) * 1920 * float(h) * 1200
                if 250 <= a <= 5500 and 0.1 < float(x) < 0.9 and 0.12 < float(y) < 0.88:
                    pool.append((f.stem, float(x), float(y), a))
            if len(pool) > 400:
                break
        order = rng.permutation(len(pool))[:80]
        picks = []
        for j in order:
            stem, x, y, a = pool[j]
            im = cv2.imread(str(RAW / f'algae/test/test/images/{stem}.jpg'))
            Hh, Ww = im.shape[:2]
            cx, cy = int(x * Ww), int(y * Hh)
            half_h = int(max(34, min(70, 0.95 * np.sqrt(a))))
            half_w = int(half_h * tile_w / tile_h)
            x1, y1 = max(0, cx - half_w), max(0, cy - half_h)
            x2, y2 = min(Ww, cx + half_w), min(Hh, cy + half_h)
            crop = im[y1:y2, x1:x2]
            # require the target to be reasonably centred and clean contrast
            g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            if g.min() > 150 or g.std() < 9:
                continue
            crop = cv2.resize(crop, (tile_w, tile_h), interpolation=cv2.INTER_CUBIC)
            picks.append(crop)
            if len(picks) == 2:
                break
        while len(picks) < 2:
            picks.append(np.full((tile_h, tile_w, 3), 200, np.uint8))
        rows.append(np.hstack(picks))
    atlas = np.vstack(rows)
    ok, buf = cv2.imencode('.png', atlas, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    assert ok
    (ASSETS / 'atlas.png').write_bytes(buf.tobytes())
    print('atlas', atlas.shape)


if __name__ == '__main__':
    build_fields()
    build_atlas()
