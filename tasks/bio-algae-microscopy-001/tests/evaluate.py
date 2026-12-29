"""Offline, all-or-nothing assignment of species-labelled cell centers."""
import json
import os
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from struct import unpack


ROOT = Path(os.environ.get('VLE_WORKSPACE_DIR', '/workspace'))
REFERENCE = Path(__file__).with_name('reference.json')
REWARD = Path(os.environ.get('VLE_LOG_DIR', '/logs/verifier')) / 'reward.txt'
TOLERANCE = 25


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key != key.strip() or key in obj:
            raise ValueError('invalid key')
        obj[key] = value
    return obj


def number(token):
    value = Decimal(token)
    if not value.is_finite() or len(token) > 64 or abs(value.as_tuple().exponent) > 100:
        raise ValueError('invalid number')
    return Fraction(value)


def load(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError('invalid submission')
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique,
                      parse_float=number, parse_int=number, parse_constant=number)


def match(pred, ref, w, h):
    if not isinstance(pred, list) or len(pred) != len(ref):
        return False
    edges = []
    for cell in pred:
        if not isinstance(cell, dict) or set(cell) != {'x', 'y', 'class'}:
            return False
        x, y = cell['x'], cell['y']
        if type(x) is not Fraction or type(y) is not Fraction:
            return False
        if not (0 <= x < w and 0 <= y < h):
            return False
        edges.append([j for j, target in enumerate(ref)
                      if cell['class'] == target['class'] and
                      (x - target['x']) ** 2 + (y - target['y']) ** 2 <= TOLERANCE ** 2])
    owner = {}

    def augment(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in owner or augment(owner[j], seen):
                owner[j] = i
                return True
        return False

    return all(augment(i, set()) for i in range(len(pred)))


def grade(root):
    pred = load(root / 'answer.json')
    truth = load(REFERENCE)
    if not isinstance(pred, dict) or set(pred) != set(truth):
        return False
    assets_dir = root / 'assets' if (root / 'assets').is_dir() else root
    for name, ref in truth.items():
        with (assets_dir / name).open('rb') as image:
            w, h = unpack('>II', image.read(24)[16:24])
        if not match(pred[name], ref, w, h):
            return False
    return True


if __name__ == '__main__':
    try:
        score = int(grade(ROOT))
    except Exception:
        score = 0
    REWARD.write_text(f'{score}\n')
