"""Check delivered PNGs and measure held-fixed objective variants and baselines."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_solver as ref


def check_png(path, detector):
    data = path.read_bytes()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    pos = 8
    chunks = []
    while pos < len(data):
        chunks.append(data[pos+4:pos+8])
        pos += int.from_bytes(data[pos:pos+4], 'big') + 12
    assert pos == len(data) and chunks[0] == b'IHDR' and chunks[-1] == b'IEND'
    assert set(chunks[1:-1]) == {b'IDAT'}
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    assert im.shape == (512, 768) and im.dtype == np.uint8
    assert np.array_equal(np.unique(im), [0, 255])
    for y in range(0, 512, 128):
        assert im[y:y+12].min() == im[y+116:y+128].min() == 255
    for view in (im, cv2.rotate(im, cv2.ROTATE_180)):
        faces = detector.detect(cv2.cvtColor(view, cv2.COLOR_GRAY2BGR))[1]
        assert faces is None or not len(faces), path
    return im, hashlib.sha256(data).hexdigest()


def main(model, out):
    cv2.setNumThreads(1)
    root = Path(__file__).resolve().parents[1]
    assets = root / 'environment/assets'
    gt = json.loads((root / 'tests/gt.json').read_text())
    groups = [[f'{group}_{i:02d}' for i in range(1, n+1)]
              for group, n in zip(ref.GROUPS, (28, 16, 16))]
    names = sum(groups, [])
    assert {p.name for p in assets.iterdir()} == {n + '.png' for n in names}
    size = sum(p.stat().st_size for p in assets.iterdir())
    assert size < 4 * 1024**2
    detector = cv2.FaceDetectorYN.create(str(model), '', (768, 512), .6, .3, 5000)
    images, hashes = zip(*(check_png(assets / (n+'.png'), detector) for n in names))
    assert len(set(hashes)) == 60
    out.mkdir(exist_ok=True)
    for start in range(0, 60, 20):
        tiles = [cv2.resize(im, (360, 240), interpolation=cv2.INTER_AREA)
                 for im in images[start:start+20]]
        assert cv2.imwrite(str(out / f'sheet{start}.png'), np.block([tiles[i:i+4] for i in range(0, 20, 4)]))
    report = dict(bytes=size, faces_both_views=0, sha256=dict(zip(names, hashes)))
    samples = ref.features(assets, groups)
    for weight in (.45, .5, .55):
        d = ref.pairwise(samples, weight)
        rows, best, second = ref.joint(ref.triples(*d))
        answer = {ref.GROUPS[g]+'_to_natural': {groups[g][r[g]]: groups[0][r[0]]
                  for r in rows.T} for g in (1, 2)}
        assert answer == gt and second-best > .06
        report[str(weight)] = dict(best=best, second=second, gap=second-best, hits=32)
        if weight != .5:
            continue
        # A stronger control: two pair costs with a shared natural subset, but
        # no blockcaps-disguised edge. An unused natural matches its own dummy.
        nb, nd = [pair.min((2, 3)) for pair in d[:2]]
        n, m = nb.shape
        matrix = np.full((m+n, n+m), np.inf)
        matrix[:m, :n], matrix[m:, n:] = nb.T, nd
        np.fill_diagonal(matrix[m:, :n], 0)
        cols = linear_sum_assignment(matrix)[1]
        shared = [cols[:m], np.argsort(cols)[n:]-m]
        assert set(shared[0]) == set(shared[1]) and len(set(shared[0])) == m
        for name in ('NN', 'Hungarian', 'Shared'):
            pred, counts = {}, []
            for g, pair in enumerate(d[:2], 1):
                cost = pair.min((2, 3)).T
                if name == 'Shared':
                    refs = shared[g-1]
                else:
                    refs = cost.argmin(1) if name == 'NN' else linear_sum_assignment(cost)[1]
                key = ref.GROUPS[g]+'_to_natural'
                pred[key] = dict(zip(groups[g], [groups[0][i] for i in refs]))
                counts.append(sum(gt[key][k] == v for k, v in pred[key].items()))
            assert sum(counts) <= (31 if name == 'Shared' else 22)
            report[name] = counts
            (out / (name+'.json')).write_text(json.dumps(pred))
    (out / 'checks.json').write_text(json.dumps(report, indent=2)+'\n')
    print({k: v for k, v in report.items() if k != 'sha256'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('model', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    main(args.model, args.out)
