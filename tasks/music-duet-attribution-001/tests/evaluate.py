import argparse
import json
from pathlib import Path


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k != k.strip() or k in result:
            raise ValueError('invalid key')
        result[k] = v
    return result


def invalid(value):
    raise ValueError('expected integers')


def correct(row, target):
    if not isinstance(row, dict) or row.keys() != target.keys():
        return False
    for key in ('ms', 'midi'):
        values = row[key]
        if type(values) is not list or len(values) != 4 or any(type(i) is not int for i in values):
            return False
    times = row['ms']
    return (row['panels'] == target['panels'] and row['midi'] == target['midi']
            and 60 <= times[0] < times[1] < times[2] < times[3] <= 270
            and all(abs(a-b) <= 20 for a, b in zip(times, target['ms'])))


def grade(path, gt):
    if not path.is_file() or path.is_symlink():
        return 0
    with path.open('rb') as f:
        data = f.read(65537)
    if len(data) > 65536:
        return 0
    try:
        pred = json.loads(data.decode('utf-8'), object_pairs_hook=unique,
                          parse_float=invalid, parse_constant=invalid)
        if not isinstance(pred, dict) or pred.keys() != gt.keys():
            return 0
        return sum(correct(pred[key], target) for key, target in gt.items())
    except (ValueError, RecursionError, OverflowError):
        return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('gt', 'pred', 'reward', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    gt = json.loads(args.gt.read_text())
    try:
        count = grade(args.pred, gt)
    except OSError:
        count = 0
    reward = int(count == len(gt))
    args.report.write_text(json.dumps(dict(correct=count, total=len(gt), reward=reward)) + '\n')
    args.reward.write_text(str(reward) + '\n')
