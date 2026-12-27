"""Exercise the public inputs and real shell verifier from the task checkout."""
from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'environment/assets'
ref = runpy.run_path(str(ROOT / 'authoring/reference_solver.py'))
series = json.loads((ASSETS / 'series.json').read_text())
t = np.array([row['t_sec'] for row in series])


def check(name, answer, expected):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        if answer is not None:
            if isinstance(answer, dict):
                answer = json.dumps(answer, allow_nan=False).encode()
            (path / 'answer.json').write_bytes(answer)
        env = dict(os.environ, VLE_LOG_DIR=tmp, VLE_WORKSPACE_DIR=tmp, VLE_PYTHON=sys.executable)
        subprocess.run(['bash', str(ROOT / 'tests/test.sh')], env=env, check=True, capture_output=True)
        report = json.loads((path / 'report.json').read_text())
        failed = [k for k, v in report.get('checks', {}).items() if not v]
        score = int((path / 'reward.txt').read_text())
        print(name, score, failed or report.get('error', ''), flush=True)
        assert score == report['reward'] == expected, (name, report)
        assert not (path / 'reward.json').exists()


def assets():
    size = sum(p.stat().st_size for p in ASSETS.iterdir())
    assert size <= 30 * 2**20
    names = {f['frame'] for f in series} | {f'plate_{c}.png' for c in 'ABCDEF'}
    assert len(names) == 359 and len(t) == 353 and np.all(np.diff(t) >= 30)
    assert {p.name for p in ASSETS.iterdir()} == names | {'series.json', 'catalog_sky.json'}
    assert all(set(row) == {'frame','t_sec','airmass'} for row in series)
    for name in names:
        raw = (ASSETS / name).read_bytes()
        pos = 8
        while pos < len(raw):
            length = int.from_bytes(raw[pos:pos+4], 'big')
            assert raw[pos+4:pos+8] in (b'IHDR', b'IDAT', b'IEND')
            pos += 12 + length
        image = cv2.imdecode(np.frombuffer(raw, np.uint8), -1)
        assert pos == len(raw) and image.dtype == np.uint16
        if name.startswith('plate_'):
            assert image.shape == (1280, 1280)
        else:
            assert image.shape == (640, 160)
    shell = (ROOT / 'solution/solve.sh').read_text()
    assert shell.split("<<'PYTHON'\n")[1] == (ROOT / 'authoring/reference_solver.py').read_text() + 'PYTHON\n'
    print('359 grayscale 16-bit PNGs, bytes including JSON:', size)


def invalid_inputs(good):
    encoded = json.dumps(good).encode()
    for label, text in [('missing', None), ('empty', b''), ('invalid UTF8', b'\xff'),
                        ('array', b'[]'), ('truncated', encoded[:-2]), ('deep', b'['*2000 + b']'*2000),
                        ('oversize', encoded + b' '*65536), ('extra', b'{"extra":0,' + encoded[1:]),
                        ('duplicate', b'{"transit":0,' + encoded[1:]),
                        ('nested duplicate', encoded.replace(b'"segment_1":', b'"segment_1":0,"segment_1":')),
                        ('padded duplicate', b'{" transit ":0,' + encoded[1:]),
                        ('padded key', encoded.replace(b'"t_mid_sec"', b'" t_mid_sec"'))]:
        check(label, text, 0)
    mid = str(good['transit']['t_mid_sec']).encode()
    for value in [b'NaN', b'Infinity', b'-Infinity', b'true', b'1e9999', b'null', b'"1"', b'{}']:
        check(str(value), encoded.replace(mid, value), 0)
    for key in ('transit', 'plate_astrometry', 'window_assignments', 'deblended_mag_diff'):
        check(key, dict(good, **{key: []}), 0)
    check('wrong jumps', dict(good, repointing_start_frames=good['repointing_start_frames'][::-1]), 0)
    for name, data in good['plate_astrometry'].items():
        trial = deepcopy(good)
        trial['plate_astrometry'][name]['mirrored'] = not data['mirrored']
        check('wrong parity ' + name, trial, 0)
        trial['plate_astrometry'][name]['mirrored'] = int(data['mirrored'])
        check('integer parity ' + name, trial, 0)
        if data['segment_index'] == 1:
            for bad in (True, 1.0, 2, '1'):
                trial = deepcopy(good)
                trial['plate_astrometry'][name]['segment_index'] = bad
                check('wrong segment ' + repr(bad), trial, 0)
    for key in good['window_assignments']:
        trial = deepcopy(good)
        slots = trial['window_assignments'][key]
        slots[:2] = slots[:2][::-1]
        check('swapped ' + key, trial, 0)
        slots[0] = slots[1]
        check('non-injective ' + key, trial, 0)
        slots[0] = {}
        check('invalid ID ' + key, trial, 0)
        slots.pop(0)
        check('missing slot ' + key, trial, 0)
    trial = deepcopy(good)
    trial['transit']['transit_star_id'] = 'S00'
    check('wrong host', trial, 0)
    gt = json.loads((ROOT / 'tests/gt.json').read_text(), parse_float=Decimal, parse_int=Decimal)
    for section in ('deblended_mag_diff', 'transit', 'plate_astrometry'):
        targets = gt['target'][section]
        for name, fields in (targets.items() if section == 'plate_astrometry' else [('', targets)]):
            for key, target in fields.items():
                if isinstance(target, (bool, str)) or key == 'segment_index':
                    continue
                tol = gt['tolerance'][section if section == 'deblended_mag_diff' else key]
                old = str((good[section][name] if name else good[section])[key]).encode()
                assert encoded.count(old) == 1
                for sign in (-1, 1):
                    for extra in (Decimal(0), Decimal('1e-15')):
                        test = str(target + sign * (tol + extra)).encode()
                        check(name + key + ' ' + test.decode(), encoded.replace(old, test), int(not extra))


def circles(images, segments, ids, radii):
    # Give the aperture baseline correct calibrated frames and every identity.
    estimates = [{} for _ in radii]
    for p, _, standard in ref['PAIRS']:
        samples = []
        for seg, labels in zip(segments, ids):
            slots = {i+1: j for j, i in enumerate(labels)}
            if p in slots:
                for k in seg:
                    samples.append(ref['transit_apertures'](images[k, [slots[p], slots[standard]]], radii))
        totals = np.sum(samples, axis=0)
        for result, (primary, base) in zip(estimates, totals):
            result[f'S{p:02d}_minus_S{standard:02d}'] = -2.5*np.log10(primary/base)
    return estimates


def main():
    assets()
    good = ref['infer'](ASSETS)
    check('blind', good, 1)
    rows, catalog, times, air = ref['inputs'](ASSETS)
    images, segments = ref['load'](ASSETS, rows)
    ids = np.array([[int(k[1:])-1 for k in v] for v in good['window_assignments'].values()])
    assert len(set.intersection(*map(set, ids))) >= 13
    lengths = list(map(len, segments))
    stacks = [ref['aligned'](images[s]) for s in segments]
    results = []
    for r, n in [(9, 9), (9.5, 9), (10, 9), (10.5, 9), (11, 9), (10, 5), (10, 7), (10, 11), (10, 13)]:
        values, ratios = ref['deblend'](stacks, ids, lengths, catalog, r, n)
        assert np.all((ratios >= .12) & (ratios <= .55))
        print('companions / primaries', ratios)
        results.append(list(values.values()))
        check(f'PSF r={r}, n={n}', dict(good, deblended_mag_diff=values), 1)
    print('PSF spreads', np.ptp(results, axis=0))
    assert np.ptp(results, axis=0).max() < .004
    consensus = np.median(results, axis=0)
    radii = np.arange(5., 10.01, .25)
    for r, values in zip(radii, circles(images, segments, ids, radii)):
        bias = consensus - list(values.values())
        print('brightening', r, bias)
        assert np.min(bias) > .12
        check(f'circle {r}', dict(good, deblended_mag_diff=values), 0)
    trial = deepcopy(good)
    for plate in trial['plate_astrometry'].values():
        plate['rotation_deg'] = 90 * round(plate['rotation_deg']/90)
    check('nearest D4, true scale and parity', trial, 0)
    radii = (6, 6.5, 7.5, 8, 9, 9.5, 10.5)
    curves, common = ref['common_flux'](images, segments, ids, radii)
    for r, f in zip(radii, curves):
        for cap in (.75, 1., 1.25, 10.):
            result = ref['transit'](times, air, f, common, cap)
            check(f'r={r}, cap={cap}', dict(good, transit=result), 1)
    uniform = np.linspace(times[0], times[-1], len(times))
    check('uniform cadence', dict(good, transit=ref['transit'](uniform, air, curves[4], common)), 0)
    uncorrected, _ = ref['load'](ASSETS, rows, correct=False)
    raw_stacks = [ref['aligned'](uncorrected[s]) for s in segments]
    mags, _ = ref['deblend'](raw_stacks, ids, lengths, catalog)
    print('no G, difference', list(mags.values()) - consensus)
    check('no G in binaries only', dict(good, deblended_mag_diff=mags), 0)
    flux, common = ref['common_flux'](uncorrected, segments, ids, [9])
    check('no G', dict(good, deblended_mag_diff=mags, transit=ref['transit'](times, air, flux[0], common)), 0)
    invalid_inputs(good)
    print('All checks passed.')


if __name__ == '__main__':
    main()
