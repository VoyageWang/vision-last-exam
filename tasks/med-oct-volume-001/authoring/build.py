"""Regenerate the OCT task in a fresh tree from the verified local material."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import sys

import numpy as np
from PIL import Image

TASK = Path(__file__).resolve().parents[1]
CASES = ['V01', 'V03', 'V04', 'V05', 'V07']
MIN_STRUCTURE = 15000


def compress(pair):
    src, dest = pair
    with Image.open(src) as im:
        assert im.size == (1024, 496) and im.mode == 'L'
        a = np.array(im)
    Image.fromarray(a).save(dest, optimize=True, compress_level=9)
    with Image.open(dest) as decoded:
        assert np.array_equal(a, np.asarray(decoded)) and not decoded.info
    return dest.stat().st_size


def read_labels(path, digest):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest and data[:4] == b'II*\0'
    off = struct.unpack_from('<I', data, 4)[0]
    pages = []
    while off:
        n = struct.unpack_from('<H', data, off)[0]
        start = off + 2
        tags = {k: v for k, _, count, v in struct.iter_unpack('<HHII', data[start:start+12*n]) if count == 1}
        off = struct.unpack_from('<I', data, start+12*n)[0]
        assert (tags[256], tags[257], tags[258], tags[259], tags[277], tags[339]) == (1024, 496, 64, 1, 1, 2)
        assert tags[279] == 496*1024*8 and len(pages) < 19
        page = np.frombuffer(data, '<i8', count=496*1024, offset=tags[273]).reshape(496, 1024)
        assert page.min() >= 0 and page.max() <= 13
        pages.append(page.astype('uint8'))
    assert len(pages) == 19
    return np.stack(pages)


def component_sizes(fluid):
    remaining = set(zip(*np.nonzero(fluid)))
    offsets = list(itertools.product((-1, 0, 1), repeat=3))
    sizes = []
    while remaining:
        stack = [remaining.pop()]
        size = 0
        while stack:
            z, y, x = stack.pop()
            size += 1
            for dz, dy, dx in offsets:
                p = (z+dz, y+dy, x+dx)
                if p in remaining:
                    remaining.remove(p)
                    stack.append(p)
        sizes.append(size)
    return sorted(sizes, reverse=True)


def longest_run(fluid):
    best = 0
    for z, x in zip(*np.nonzero(fluid.any(axis=1))):
        edges = np.flatnonzero(np.diff(np.pad(fluid[z, :, x], 1)))
        best = max(best, int(max(edges[1::2] - edges[::2])))
    return best


def build(source):
    survey = {r['case']: r for r in json.loads((source/'oracle.json').read_text())}
    checked = {r['case']: r for r in json.loads((source/'components.json').read_text())}
    order = CASES.copy()
    random.Random(20261227).shuffle(order)
    jobs, audit, volumes = [], {}, {}
    for i, case in enumerate(order, 1):
        key = f'vol_{i:02}'
        row = survey[case]
        name = row['name']
        assets = TASK/'environment/assets'/key
        masks = TASK/'tests/masks'/key
        for folder in (assets, masks):
            folder.mkdir(exist_ok=True)
            assert not any(folder.iterdir())
        jobs.extend((source/'selected'/case/f'{z:02}.png', assets/f'slice_{z:02}.png') for z in range(19))
        label = 'labelsTr/' + name + '.tif'
        m = read_labels(source/'paired/OCTAVE/nnUNet_raw/Dataset001_OCTAVE'/label, row['sha256'][label])
        fluid = m == 3
        area = fluid.sum((1, 2)).tolist()
        sizes = component_sizes(fluid)
        span = longest_run(fluid)
        assert area == row['area'] and span == row['max_flu'][0]
        assert sizes == [c['voxels'] for c in checked[case]['components']]
        peak = int(np.argmax(area))
        assert area.count(area[peak]) == 1
        for z in range(peak-1, peak+2):
            Image.fromarray(fluid[z]).save(masks/f'slice_{z:02}.png', optimize=True)
        y, x = np.nonzero(fluid[peak])
        j = int(np.argmin((y-y.mean())**2 + (x-x.mean())**2))
        erm, srm = int((m == 12).sum()), int((m == 1).sum())
        assert [erm, srm] == [row['counts'][12], row['counts'][1]]
        volumes[key] = dict(central_slice_has_fluid=area[9] > 0, has_epiretinal_membrane=erm >= MIN_STRUCTURE,
                            has_subretinal_material=srm >= MIN_STRUCTURE, peak_fluid_slice=peak,
                            fluid_point_xy=[int(x[j]), int(y[j])], max_axial_fluid_span_px=span)
        audit[key] = dict(case=case, source_name=name, flu_by_slice=area, erm=erm, srm=srm,
                          total=sum(area), largest=sizes[0], component_count=len(sizes), sha256=row['sha256'])
    assert sum(v['central_slice_has_fluid'] for v in volumes.values()) == 3
    answer = dict(volumes=volumes,
                  ranking_by_total_3d_fluid_desc=sorted(audit, key=lambda k: -audit[k]['total']),
                  ranking_by_largest_3d_pocket_desc=sorted(audit, key=lambda k: -audit[k]['largest']))
    gt = dict(answer=answer, peak_tolerance_slices=1, dilation_radius_px=3,
              span_tolerance_px=6, min_structure_voxels=MIN_STRUCTURE)
    with ThreadPoolExecutor(8) as pool:
        size = sum(pool.map(compress, jobs))
    assert len(jobs) == 95 and size <= 30*2**20, size
    (TASK/'tests/gt.json').write_text(json.dumps(gt, indent=2)+'\n')
    (TASK/'authoring/selection.json').write_text(json.dumps(audit, indent=2)+'\n')
    print(size, 'bytes', order, answer)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
