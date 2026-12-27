"""Rebuild v3 labels from the four known component TIFFs, not from radar PNGs.

python -I authoring/recompute.py DIRECTORY > reconstructed.json
Requires rasterio, OpenCV, NumPy and SciPy.
"""
import json
from pathlib import Path
import sys

import cv2
import numpy as np
import rasterio
from scipy import ndimage as ndi

# Footwall, block 1 and block 2 source centers, sampling step and initial quarter-turn.
CROPS = [
    ('IT', (1190, 920), (950, 960), (835, 798), .82, 1),
    ('NV', (710, 890), (710, 583), (611, 586), .60, 2),
    ('IT', (890, 565), (900, 826), (1017, 1023), .74, 3),
    ('NV', (810, 882), (745, 635), (678, 573), .58, 0),
    ('NV', (625, 881), (647, 637), (794, 575), .68, 1),
    ('IT', (635, 830), (870, 856), (985, 962), .75, 0),
    ('NV', (1010, 665), (736, 575), (667, 638), .62, 3),
    ('IT', (980, 1209), (998, 1003), (893, 879), .79, 2),
]
WAVELENGTH = {'C': 55.46576, 'S': 96.400, 'L': 236.057}


def raster(name, scale):
    with rasterio.open(Path(sys.argv[1]) / name) as src:
        return src.read(1, masked=True).filled(np.nan) * scale


def measure(grids, origin, center, step, pose, points, italy):
    row, col = np.mgrid[-180:564, -180:564]
    x, y = col - center[0], row - center[1]
    for _ in range(pose % 4):
        x, y = y, -x
    col, row = origin[0] + step*x, origin[1] + step*y
    if italy:
        col, row = 2.5*col - 300, 2.5*row - 500
    data = np.array([cv2.remap(grid, col.astype('f'), row.astype('f'), cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
                     for grid in grids], dtype=float)
    missing = ~np.isfinite(data).all(axis=0)
    if missing.any():
        i, j = ndi.distance_transform_edt(missing, return_distances=False, return_indices=True)
        data = data[:, i, j]
    filtered = ndi.gaussian_filter(data, (0, 3.2, 3.2))
    values = []
    for x, y in np.array(points) + 180:
        assert not missing[y-5:y+6, x-5:x+6].any()
        values.append(filtered[:, y-5:y+6, x-5:x+6].mean(axis=(1, 2)))
    return np.array(values)


def main():
    here = Path(__file__).resolve().parent
    survey = json.loads((here.parent / 'environment/assets/survey.json').read_text())
    geometry = json.loads((here / 'geometry.json').read_text())
    sources = {'IT': (raster('Amatrice_EW.tiff', 1), raster('Amatrice_vertical.tiff', -1)),
               'NV': (raster('East_West_Coseismic.tif', 1000), raster('Vertical_Coseismic.tif', 1000))}
    scenes = {}
    for i, (src, foot, first, second, step, pose) in enumerate(CROPS, 1):
        name = f'scene_{i:02}'
        site = survey['sites'][name]
        pts = site['targets']
        datum = measure(sources[src], foot, (120, 191), step, pose, site['references'][:1], src == 'IT')
        b1 = measure(sources[src], first, (277, 123), step, pose+1, pts[:2], src == 'IT')
        b2 = measure(sources[src], second, (277, 260), step, pose+2, pts[2:], src == 'IT')
        rows, waves = [], []
        for tr in [None, *geometry[name]['passes']]:
            look = survey['tiles'][tr['id'] if tr else name]['look']
            mat = np.array(tr['matrix']) if tr else np.eye(2)
            vals, v = np.linalg.eigh(mat.T @ mat)
            rotation = mat @ (v / np.sqrt(vals)) @ v.T
            rows.append([site['east'] @ rotation @ look[:2], look[2]])
            waves.append(WAVELENGTH[tr['band'] if tr else 'C'])
        targets = []
        for e, u in np.vstack((b1, b2)) - datum:
            los = np.array(rows) @ [e, u]
            rad = 4*np.pi*los / waves
            targets.append(dict(cycles=np.floor(rad / (2*np.pi) + .5).astype(int).tolist(),
                                rad=rad.tolist(), los_mm=los.tolist(), east_mm=e, up_mm=u))
        scenes[name] = dict(**geometry[name], targets=targets)
    order = sorted(scenes, key=lambda k: min(t['up_mm'] for t in scenes[k]['targets']))
    print(json.dumps(dict(scenes=scenes, order=order), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
