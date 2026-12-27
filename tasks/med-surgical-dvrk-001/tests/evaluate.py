#!/usr/bin/env python3
"""Offline binary verification of stereo measurements."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key != key.strip() or key.strip() in obj:
            raise ValueError('noncanonical or repeated key')
        obj[key] = value
    return obj


def invalid_constant(token):
    raise ValueError('nonfinite number')


def read_answer(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 1048576:
        raise ValueError('missing or oversized answer')
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object,
                      parse_float=Decimal, parse_constant=invalid_constant)


def fields(obj, keys):
    return type(obj) is dict and obj.keys() == set(keys)


TOLERANCES = {
    'median_3d_clearance_mm': Decimal('2.5'),
    'min_2d_left_tip_gap_px': Decimal('8'),
    'clearance_3d_at_min_2d_mm': Decimal('3'),
    'tool_right_jaw_angle_deg': Decimal('8'),
    'tool_left_jaw_angle_deg': Decimal('8'),
}


def grade(pred, gt):
    if not fields(pred, gt) or not fields(pred['clips'], gt['clips']):
        return ['schema']
    errors = []
    rank = 'ranking_by_median_3d_clearance'
    if pred[rank] != gt[rank]:
        errors.append(rank)
    for clip, expected in gt['clips'].items():
        item = pred['clips'][clip]
        if not fields(item, TOLERANCES):
            errors.append(clip + '.schema')
            continue
        for key, tol in TOLERANCES.items():
            value = item[key]
            target = expected[key]
            if (type(value) not in (int, Decimal) or not Decimal(value).is_finite()
                    or not target - tol <= value <= target + tol):
                errors.append(clip + '.' + key)
    return errors


def main():
    parser = argparse.ArgumentParser()
    for name in ('gt', 'pred', 'reward', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    gt = json.loads(args.gt.read_text(encoding='utf-8'), parse_float=Decimal)
    try:
        pred = read_answer(args.pred)
    except (ValueError, OSError, OverflowError, RecursionError, InvalidOperation):
        failures = ['missing or invalid JSON']
    else:
        failures = grade(pred, gt)
    reward = int(not failures)
    report = {'reward': reward, 'failures': failures}
    for path in (args.report, args.reward):
        path.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    args.reward.write_text(f'{reward}\n', encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
