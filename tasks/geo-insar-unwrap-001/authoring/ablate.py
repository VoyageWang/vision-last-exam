"""V3 shortcut controls. Run with OPENBLAS_NUM_THREADS=1 python -I authoring/ablate.py."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from scipy import fft, ndimage as ndi

TASK = Path(__file__).resolve().parents[1]
ASSETS = TASK / 'environment/assets'
solver = runpy.run_path(str(TASK / 'solution/invert.py'))
solve = solver['solve']
globals_ = solve.__globals__
TAU = 2*np.pi


def poisson(p, valid):
    # Natural boundaries, uniform weights, including the fault band.
    rhs = np.zeros_like(p)
    eig = np.zeros_like(p)
    for a, b, c in [(p, rhs, eig), (p.T, rhs.T, eig.T)]:
        gradient = (np.diff(a, axis=0) + np.pi) % TAU - np.pi
        b[:-1] -= gradient
        b[1:] += gradient
        c += (2 - 2*np.cos(np.pi*np.arange(len(a))/len(a)))[:, None]
    eig[0, 0] = 1
    return fft.idctn(fft.dctn(rhs) / eig)


def paths(p, valid):
    # Breadth-first 4-connected integration inside each island, without denoising.
    lab, _ = ndi.label(valid)
    field = p.copy()
    for block, sl in enumerate(ndi.find_objects(lab), 1):
        mask = lab[sl] == block
        seed = np.flatnonzero(mask)[0]
        reached = np.zeros_like(mask)
        reached.flat[seed] = True
        frontier = np.array([seed])
        raw = p[sl].ravel()
        out = raw.copy()
        stride = mask.shape[1]
        while frontier.size:
            i = np.repeat(frontier, 4)
            j = i + np.tile([-stride, stride, -1, 1], len(frontier))
            ok = (j >= 0) & (j < mask.size) & (abs(i % stride - j % stride) <= 1)
            i, j = i[ok], j[ok]
            ok = mask.flat[j] & ~reached.flat[j]
            i, j = i[ok], j[ok]
            out[j] = raw[j] + TAU*np.rint((out[i] - raw[j])/TAU)
            reached.flat[j] = True
            frontier = np.unique(j)
        field[sl][mask] = out[mask.ravel()]
    return field


def similarity(matches):
    # Give the baseline dense, noise-free correspondences from the blind affine fit
    # and the correct handedness. Only the model class is restricted.
    points = solver['GRID'][:, ::17].T.copy()
    result = copy.deepcopy(matches)
    for passes in result.values():
        for tr in passes:
            mat = np.array(tr['matrix'])
            mirror = np.diag([np.sign(np.linalg.det(mat)), 1])
            mapped = points @ mat.T + tr['shift']
            fit, _ = cv2.estimateAffinePartial2D(points @ mirror, mapped, ransacReprojThreshold=100.)
            tr.update(matrix=(fit[:, :2] @ mirror).tolist(), shift=fit[:, 2].tolist())
    return result


def grade(name, pred, truth):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path / 'answer.json').write_text(json.dumps(pred, allow_nan=False))
        subprocess.run(['bash', TASK / 'tests/test.sh'], env=dict(os.environ, VLE_PYTHON=sys.executable,
                       VLE_WORKSPACE_DIR=folder, VLE_LOG_DIR=folder), check=True)
        report = json.loads((path / 'report.json').read_text())
        assert report['reward'] == int(name == 'blind'), report
        assert all(f.startswith(('scenes.', 'order')) for f in report['failures'])
    def rows(data, key):
        return np.array([[t[key] for t in data['scenes'][k]['targets']] for k in sorted(data['scenes'])])
    wrong = np.count_nonzero(rows(pred, 'cycles') != rows(truth, 'cycles'))
    diff = (rows(pred, 'rad') - rows(truth, 'rad')).reshape(16, 2, 3)
    slips = np.count_nonzero(abs(diff[:, 1] - diff[:, 0]) > np.pi)
    print(name, 'reward', report['reward'], 'wrong cycles', wrong, 'intra-block differences > pi', slips,
          'max LOS mm', abs(rows(pred, 'los_mm') - rows(truth, 'los_mm')).max(), flush=True)


def experiment():
    survey = json.loads((ASSETS / 'survey.json').read_text())
    quality = {k: (cv2.imread(str(ASSETS / f'{k}_quality.png'), -1)/65535).astype('f')
               for k in survey['tiles']}
    matches = solver['register'](quality, survey)
    partial = similarity(matches)
    results = {}
    for method in ['blind', 'similarity', 'paths', 'poisson', 'broad', 'no_dem', 'plane', 'no_lifts']:
        for key in ('unwrap', 'resolve', 'calibrate', 'poly', 'blur'):
            globals_[key] = solver[key]
        chosen = partial if method == 'similarity' else matches
        globals_['register'] = lambda q, s: chosen
        if method in ('paths', 'poisson'):
            globals_['unwrap'] = paths if method == 'paths' else poisson
        if method == 'broad':
            globals_['blur'] = lambda x, s: solver['blur'](x, 4.5 if s == 1.05 else s)
        if method == 'no_dem':
            def no_dem(p, q, dem, site, look, tr):
                field, row, _, mask = solver['calibrate'](p, q, dem*0, site, look, tr)
                return field, row, 0., mask
            globals_['calibrate'] = no_dem
        if method == 'plane':
            def plane(x, y, h):
                design = solver['poly'](x, y, h)
                design[3:6] = 0
                return design
            globals_['poly'] = plane
        infeasible = []
        def attempt(los, matrix, n, periods, pts, measured):
            try:
                return solver['resolve'](los, matrix, n, periods, pts, measured)
            except ValueError as exc:
                if 'not enough values to unpack' not in str(exc):
                    raise
                # When corrupted gradients leave no feasible pair, keep the native gauge.
                infeasible.append(pts)
                return np.zeros(3)
        if method == 'no_lifts':
            globals_['resolve'] = lambda *args: np.zeros(3)
        elif method != 'blind':
            globals_['resolve'] = attempt
        with contextlib.redirect_stdout(io.StringIO()):
            results[method] = solve(ASSETS)
        print(method, 'blocks without two feasible candidates', len(infeasible), flush=True)
    return results, partial


if __name__ == '__main__':
    predictions, partial = experiment()
    truth = json.loads((TASK / 'tests/gt.json').read_text())
    rms = []
    for name, passes in partial.items():
        for tr in passes:
            ref = next(t for t in truth['scenes'][name]['passes'] if t['id'] == tr['id'])
            diff = np.subtract(tr['matrix'], ref['matrix']) @ solver['GRID']
            diff += np.subtract(tr['shift'], ref['shift'])[:, None]
            rms.append(np.sqrt((diff**2).sum(0).mean()))
    print('similarity full-grid RMS range', min(rms), max(rms))
    assert min(rms) > 6
    for name, pred in predictions.items():
        grade(name, pred, truth)
