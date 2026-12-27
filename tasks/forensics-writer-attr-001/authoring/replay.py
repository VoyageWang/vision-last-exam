"""Verify the private source manifest against original TIFFs, released pixels and GT."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def main(pages, manifest):
    cv2.setNumThreads(1)
    root = Path(__file__).resolve().parents[1]
    sources = json.loads(manifest.read_text())
    folders = ['p1-copy-normal', 'p2-copy-upper', 'p3-copy-forged']
    groups = ['natural', 'blockcaps', 'disguised']
    links = [{} for _ in groups]
    inverted = [0, 0, 0]
    assert len(sources) == 60
    for name, record in sources.items():
        group = groups.index(name.split('_')[0])
        code = record['code']
        assert code[-2:] == f'0{group+1}'
        links[group][name] = code[:-2]
        path = pages / folders[group] / (code+'.tif')
        assert hashlib.md5(path.read_bytes()).hexdigest() == record['md5']
        original = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        assert original.shape == (3507, 2480)
        angle, scale = record['angle'], record['scale']
        assert abs(angle) <= 2.5 and .92 <= scale <= 1.08
        matrix = cv2.getRotationMatrix2D((1240, 1753), angle, scale)
        page = cv2.warpAffine(original, matrix, (2480, 3507), flags=cv2.INTER_CUBIC, borderValue=255)
        image = np.full((512, 768), 255, np.uint8)
        assert len(record['boxes']) == 4
        for k, (left, top, right, bottom) in enumerate(record['boxes']):
            assert 806 <= left <= 1074 and right-left == 768 and bottom-top == 104
            fragment = page[top:bottom, left:right]
            image[128*k+12:128*k+116] = np.where(fragment < 160, 0, 255)
        if record['inverted']:
            inverted[group] += 1
            image = image[::-1, ::-1]
        target = root / 'environment/assets' / (name+'.png')
        assert hashlib.sha256(target.read_bytes()).hexdigest() == record['sha256']
        assert np.array_equal(image, cv2.imread(str(target), cv2.IMREAD_UNCHANGED)), name
    assert inverted == [0, 8, 8]
    natural = {writer: key for key, writer in links[0].items()}
    assert len(natural) == 28
    assert len(set(links[1].values())) == 16 and set(links[1].values()) == set(links[2].values())
    gold = {groups[g]+'_to_natural': {key: natural[writer] for key, writer in links[g].items()}
            for g in (1, 2)}
    assert gold == json.loads((root/'tests/gt.json').read_text())
    print('Verified TIFF-to-PNG replay, 60/60; derived links, 32/32; inversions:', inverted)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('pages', type=Path)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    main(args.pages, args.manifest)
