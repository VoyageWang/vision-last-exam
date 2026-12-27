"""All-or-nothing offline comparison. No submitted code is executed."""
import json
import os
import stat
import sys
from decimal import Decimal, localcontext
from pathlib import Path

LIMIT = 131072
TOLERANCE = {'matrix': Decimal('0.006'), 'tropo_rad_per_km': Decimal('0.35'),
             'shift': Decimal('1'), 'rad': Decimal('1.5'), 'los_mm': Decimal('6.5'),
             'east_mm': Decimal('8'), 'up_mm': Decimal('8')}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if not key or key != key.strip() or key in result:
            raise ValueError('invalid key')
        result[key] = value
    return result


def invalid(_):
    raise ValueError('invalid number')


def load(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= LIMIT:
            raise ValueError('invalid file')
        data = f.read(LIMIT + 1)
    if len(data) != info.st_size:
        raise ValueError('input too long')
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique,
                      parse_constant=invalid, parse_float=Decimal)


def check_shape(value, truth, key=None):
    if type(truth) is dict:
        if type(value) is not dict or value.keys() != truth.keys():
            raise ValueError('invalid object schema')
        for k, expected in truth.items():
            check_shape(value[k], expected, k)
    elif type(truth) is list:
        if type(value) is not list or len(value) != len(truth):
            raise ValueError('invalid list length')
        for v, t in zip(value, truth):
            check_shape(v, t, key)
    elif key in TOLERANCE:
        if type(value) not in (int, Decimal) or not Decimal(value).is_finite():
            raise ValueError('expected finite number')
    else:
        if type(value) is not type(truth):
            raise ValueError('invalid value type')


def collect_failures(value, truth, path='', key=None):
    failures = []
    if type(truth) is dict:
        for k, expected in truth.items():
            sub = f'{path}.{k}' if path else k
            failures.extend(collect_failures(value[k], expected, sub, k))
    elif type(truth) is list:
        if key == 'order':
            if len(set(value)) != len(truth):
                raise ValueError('non-unique scene order')
            if value != truth:
                failures.append(path)
        else:
            for idx, (v, t) in enumerate(zip(value, truth)):
                failures.extend(collect_failures(v, t, f'{path}[{idx}]', key))
    elif key in TOLERANCE:
        delta = TOLERANCE[key]
        if not (truth - delta <= value <= truth + delta):
            failures.append(path)
    else:
        if value != truth:
            failures.append(path)
    return failures


def main():
    workspace, log = map(Path, sys.argv[1:])
    try:
        with localcontext() as ctx:
            ctx.prec = 80
            pred = load(workspace / 'answer.json')
            gt = load(Path(__file__).with_name('gt.json'))
            check_shape(pred, gt)
            ids = [p['id'] for scene in pred['scenes'].values() for p in scene['passes']]
            failures = collect_failures(pred, gt)
            if len(set(ids)) != len(ids):
                failures.append('non-injective pass assignment')
            reward = int(not failures)
            report = {'reward': reward, 'failures': failures}
    except Exception as exc:
        reward = 0
        report = {'reward': 0, 'failures': [str(exc)[:200]]}
    log.mkdir(parents=True, exist_ok=True)
    (log / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    (log / 'reward.txt').write_text(f'{reward}\n')


if __name__ == '__main__':
    main()
