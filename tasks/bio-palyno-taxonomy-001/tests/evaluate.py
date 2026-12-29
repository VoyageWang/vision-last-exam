"""Offline, all-or-nothing assignment of anonymous palynomorph taxa."""
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get('VLE_WORKSPACE_DIR', '/workspace'))
LOG_DIR = Path(os.environ.get('VLE_LOG_DIR', '/logs/verifier'))
REFERENCE = Path(__file__).with_name('gt.json')
MAX_BYTES = 65536


def unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate key')
        obj[key] = value
    return obj


def reject_constant(_):
    raise ValueError('non-standard JSON constant')


def load(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('submission is not a regular file')
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('submission too large')
    raw = path.read_text(encoding='utf-8')
    return json.loads(raw, object_pairs_hook=unique_pairs,
                      parse_constant=reject_constant)


def grade(root):
    pred = load(root / 'answer.json')
    truth = json.loads(REFERENCE.read_text(encoding='utf-8'))
    allowed = set(truth.values())
    if not isinstance(pred, dict) or set(pred) != {'labels'}:
        return 0
    labels = pred['labels']
    if not isinstance(labels, dict) or set(labels) != set(truth):
        return 0
    for name, label in truth.items():
        value = labels[name]
        if type(value) is not str or value not in allowed or value != label:
            return 0
    return 1


if __name__ == '__main__':
    try:
        score = grade(ROOT)
    except Exception:
        score = 0
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / 'reward.txt').write_text(f'{score}\n', encoding='utf-8')
