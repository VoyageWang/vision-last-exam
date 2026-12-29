"""Deterministic microalgae field reader. Uses only delivered pixels."""
import json
import os
from pathlib import Path

import cv2
import numpy as np

WORKSPACE = Path(os.environ.get('VLE_WORKSPACE_DIR', '/workspace'))
ASSETS = WORKSPACE / 'assets' if (WORKSPACE / 'assets').is_dir() else WORKSPACE
OUT = WORKSPACE / 'answer.json'


def classify(area, rg, gb):
    if gb < 6 and rg >= 9:
        return 'Porphyridium'
    if area >= 1700 and gb >= 15:
        return 'Haematococcus'
    if area >= 900 and rg >= 4.5:
        return 'Effrenium'
    if area >= 900:
        return 'Platymonas'
    if area >= 500:
        return 'Dunaliella salina'
    return 'Chlorella'


def read_field(path):
    im = cv2.imread(str(path))
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bg = cv2.medianBlur(gray.astype(np.uint8), 51).astype(np.float32)
    depth = bg - gray
    mask = (depth > 8).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    b, g, r = cv2.split(im.astype(np.float32))
    chroma = im.max(2).astype(np.float32) - im.min(2).astype(np.float32)
    found = []
    for i in range(1, n):
        area = int(stats[i, 4])
        if area < 120:
            continue
        m = lab == i
        gb = float((g - b)[m].mean())
        rg = float((r - g)[m].mean())
        if gb < -0.3 or float(depth[m].mean()) < 18.8:
            continue
        if area < 144 or float(chroma[m].mean()) < 7.08:
            continue
        x, y = cent[i]
        found.append(dict(x=round(float(x), 2), y=round(float(y), 2),
                          **{'class': classify(area, rg, gb)}))
    return found


def main():
    answer = {}
    for path in sorted(ASSETS.glob('field_*.png')):
        answer[path.name] = read_field(path)
    OUT.write_text(json.dumps(answer, indent=1) + '\n')


if __name__ == '__main__':
    main()
