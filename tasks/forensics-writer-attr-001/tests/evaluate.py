#!/usr/bin/env python3
"""Grade two injections selecting the same sixteen natural references."""
import argparse
import json
import os
from pathlib import Path
import stat


NATURALS = {f'natural_{i:02d}' for i in range(1, 29)}


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key != key.strip() or key.strip() in obj:
            raise ValueError('duplicate or whitespace-padded JSON key')
        obj[key] = value
    return obj


def reject_constant(_):
    raise ValueError('invalid JSON number')


def load_answer(path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('not a regular file')
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError('oversized answer')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def judge(pred_path, gt):
    try:
        pred = load_answer(pred_path)
    except (OSError, ValueError, RecursionError, OverflowError):
        return 0, {'error': 'missing or malformed answer'}
    if not isinstance(pred, dict) or pred.keys() != gt.keys():
        return 0, {'error': 'expected exactly two specified mappings'}
    hits = {}
    selected = None
    for name, truth in gt.items():
        mapping = pred[name]
        if not isinstance(mapping, dict) or mapping.keys() != truth.keys():
            return 0, {'error': f'{name}: invalid specimen IDs'}
        if not all(isinstance(v, str) and v in NATURALS for v in mapping.values()):
            return 0, {'error': f'{name}: invalid reference ID'}
        writers = set(mapping.values())
        if len(writers) != 16:
            return 0, {'error': f'{name}: not an injection'}
        if selected is not None and writers != selected:
            return 0, {'error': 'mappings must select the same 16 references'}
        selected = writers
        hits[name] = sum(mapping[k] == v for k, v in truth.items())
    exact = sum(hits.values())
    return int(exact == 32), {'matches': hits, 'exact_matches': exact, 'total': 32}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('gt', 'pred', 'reward', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    gt = json.loads(args.gt.read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    reward, details = judge(args.pred, gt)
    args.reward.write_text(f'{reward}\n', encoding='utf-8')
    args.report.write_text(json.dumps({'reward': reward, **details}, indent=2) + '\n', encoding='utf-8')
