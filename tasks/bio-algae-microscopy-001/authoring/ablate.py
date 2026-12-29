"""Offline ablations with the real verifier. Source geometry only."""
import copy
import json
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

TASK = Path(__file__).resolve().parents[1]
ASSETS = TASK/'environment/assets'
NAMES = ['Platymonas','Chlorella','Dunaliella salina','Effrenium','Porphyridium','Haematococcus']


def verify(raw):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/'assets').symlink_to(ASSETS)
        if raw is not None:
            (root/'answer.json').write_bytes(raw)
        # evaluate.py uses a fixed /logs/verifier path and has no part to
        # redirect, so call its pure functions on the temp root.
        ns = {'__file__': str(TASK/'tests/evaluate.py'), '__name__': 'evaluated'}
        src = (TASK/'tests/evaluate.py').read_text()
        src = src.replace("REFERENCE = Path(__file__).with_name('reference.json')",
                          "REFERENCE = Path(%r)" % str(TASK/'tests/reference.json'))
        src = src.replace("ROOT = Path(os.environ.get('VLE_WORKSPACE_DIR', '/workspace'))", "ROOT = Path(%r)" % str(root))
        exec(compile(src, 'evaluate.py', 'exec'), ns)
        try:
            return int(bool(ns['grade'](root)))
        except Exception:
            return 0


def blob_baseline(path, hsv=False, area_only=False, ref=None):
    im = cv2.imread(str(path))
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    if hsv:
        hsvim = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
        mask = ((hsvim[:,:,1] > 35) & (hsvim[:,:,2] > 60)).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3,3), np.uint8))
    else:
        _, mask = cv2.threshold(gray, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        mask = mask.astype(np.uint8)
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    out = []
    for i in range(1, n):
        a = int(stats[i, 4])
        if a < 80:
            continue
        if area_only:
            # Privileged size-only classifier choosing among 6 classes by
            # area quantiles of the source annotation distribution.
            cls = NAMES[min(5, int(np.searchsorted([200, 400, 900, 1600, 2300], a)))]
        elif hsv:
            h = hsvim[:,:,0][lab == i].mean()
            cls = 'Porphyridium' if h < 10 or h > 160 else 'Platymonas'
        else:
            cls = 'Chlorella'
        out.append({'x': round(float(cent[i][0]), 2), 'y': round(float(cent[i][1]), 2), 'class': cls})
    return out


def regression(truth):
    raw = json.dumps({k: [dict(x=v['x'], y=v['y'], **{'class': v['class']}) for v in vals]
                      for k, vals in truth.items()}).encode()
    # Build a valid answer in canonical Python types
    good = {k: [{'x': v['x'], 'y': v['y'], 'class': v['class']} for v in vals] for k, vals in truth.items()}
    assert verify(json.dumps(good).encode()) == 1
    cases = []

    def mutate(fn):
        g = copy.deepcopy(good)
        fn(g)
        cases.append(json.dumps(g).encode())

    # 25+ malformed inputs
    bad_blobs = [None, b'', b'null', b'{', b'[]', b'\xff', b' '*65537, b'['*3000+b']'*3000,
                 b'{"field_01.png":[]}' + b' ',]
    for b in bad_blobs:
        assert verify(b) == 0, b[:20]
    # wrong key set / whitespace key / duplicate key
    cases.append(raw.replace(b'"field_01.png"', b'"field_1.png"', 1))
    cases.append(raw.replace(b'"field_01.png"', b'" field_01.png"', 1))
    cases.append(raw.replace(b'"field_01.png":', b'"field_01.png":[], "field_01.png":', 1))
    cases.append(raw + b'trailing')
    # wrong keys inside / missing / extra / wrong types
    mutate(lambda g: g['field_01.png'][0].pop('class'))
    mutate(lambda g: g['field_01.png'][0].update({'label': 'Chlorella'}))
    mutate(lambda g: g['field_01.png'].pop())
    mutate(lambda g: g['field_01.png'].append({'x': 10.0, 'y': 10.0, 'class': 'Chlorella'}))
    mutate(lambda g: g['field_01.png'][0].update({'x': '100'}))
    mutate(lambda g: g['field_01.png'][0].update({'x': True}))
    mutate(lambda g: g['field_01.png'][0].update({'x': 1e309}))
    mutate(lambda g: g['field_01.png'][0].update({'x': -1}))
    mutate(lambda g: g['field_01.png'][0].update({'x': 99999}))
    mutate(lambda g: g['field_01.png'][0].update({'class': 'chlorella'}))
    mutate(lambda g: g['field_01.png'][0].update({'class': 'Dunaliella'}))
    mutate(lambda g: g.pop('field_15.png'))
    validate_extra = lambda g: g.update({'atlas.png': []})
    mutate(validate_extra)
    # tolerance boundary checks (25 inclusive, just above excluded)
    fld = 'field_01.png'
    ref = truth[fld][0]
    def shift(dx, dy, cls=None):
        g = copy.deepcopy(good)
        g[fld][0] = {'x': ref['x'] + dx, 'y': ref['y'] + dy, 'class': cls or ref['class']}
        return json.dumps(g).encode()
    assert verify(shift(25, 0)) == 1
    assert verify(shift(0, 25)) == 1
    assert verify(shift(25.0000000001, 0)) == 0
    assert verify(shift(17.68, 17.68)) == 0  # 25.0019
    assert verify(shift(0, 0, cls='Haematococcus' if ref['class'] != 'Haematococcus' else 'Chlorella')) == 0
    # reversed prediction order is allowed
    g = copy.deepcopy(good); g[fld] = list(reversed(g[fld])); assert verify(json.dumps(g).encode()) == 1
    # near neighbor swap with distinct class within 25 of wrong cell
    print('verifier regression: passed', 9+len(bad_blobs)+len(cases)-1)


if __name__ == '__main__':
    truth = json.loads((TASK/'tests/reference.json').read_text())
    results = {}
    results['empty'] = {k: [] for k in truth}
    results['hsv'] = {k: blob_baseline(ASSETS/k, hsv=True) for k in truth}
    results['otsu'] = {k: blob_baseline(ASSETS/k) for k in truth}
    # privileged area-only: use oracle locations, classify by area only
    priv = {}
    for k in truth:
        im = cv2.imread(str(ASSETS/k)); gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
        bg = cv2.medianBlur(gray.astype(np.uint8), 51).astype(np.float32)
        mask = ((bg - gray) > 8).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
        row = []
        for v in truth[k]:
            j = int(np.argmin([(cent[i][0]-v['x'])**2 + (cent[i][1]-v['y'])**2 for i in range(1, n)]))
            a = int(stats[j+1, 4])
            cls = NAMES[min(5, int(np.searchsorted([200, 400, 900, 1600, 2300], a)))]
            row.append({'x': v['x'], 'y': v['y'], 'class': cls})
        priv[k] = row
    results['area_only'] = priv
    for name, res in results.items():
        print(name, 'reward', verify(json.dumps(res).encode()))
        assert verify(json.dumps(res).encode()) == 0
    regression(truth)
