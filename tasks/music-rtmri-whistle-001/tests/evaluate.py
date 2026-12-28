"""Binary all-clips verifier. Never round a submitted number."""
import argparse
import json
import os
import stat
from decimal import Decimal as D
from pathlib import Path

LIMIT = 65536
TOLERANCES = {'audio_offset_sec': D('0.10'), 'peak_pitch_time_sec': D('0.12')}
FIELDS = {'audio_id', *TOLERANCES}
POOL = {f'audio_{i:02d}' for i in range(1, 23)}


def unique(pairs):
    obj = {}
    for k, v in pairs:
        if k != k.strip() or k in obj:
            raise ValueError('noncanonical or duplicate key')
        obj[k] = v
    return obj


def reject(_):
    raise ValueError('non-finite token')


def read_answer(path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('regular file required')
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError('too large')
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique,
                      parse_int=D, parse_float=D, parse_constant=reject)


def evaluate(gt, pred):
    if type(pred) is not dict or pred.keys() != gt.keys():
        return {'reward': 0, 'error': 'Expected exactly the specified clip IDs.'}
    by_audio = {}
    results = {}
    for clip, reference in gt.items():
        row = pred[clip]
        errors = results[clip] = []
        if type(row) is not dict or row.keys() != FIELDS:
            errors.append('invalid fields')
            continue
        aid = row['audio_id']
        if type(aid) is not str or aid not in POOL:
            errors.append('invalid audio_id')
        else:
            by_audio.setdefault(aid, []).append(clip)
            if aid != reference['audio_id']:
                errors.append('wrong match')
        for field, tol in TOLERANCES.items():
            x, target = row[field], reference[field]
            if type(x) is not D or not x.is_finite():
                errors.append(f'{field}: expected finite number')
            elif field == 'audio_offset_sec' and not D('0.10') <= x <= D('1.80'):
                errors.append('audio_offset_sec: out of range')
            elif field == 'peak_pitch_time_sec' and not D('0') <= x <= D('4.50'):
                errors.append('peak_pitch_time_sec: out of range')
            # Only the short, trusted decimal endpoints participate in arithmetic.
            elif not target - tol <= x <= target + tol:
                errors.append(f'{field}: outside tolerance')
    for clips in by_audio.values():
        if len(clips) > 1:
            for clip in clips:
                results[clip].append('audio_id reused')
    return {'reward': int(not any(results.values())), 'errors_by_clip': results}


def main():
    parser = argparse.ArgumentParser()
    for name in ('gt', 'pred', 'reward', 'report'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    gt = read_answer(args.gt)
    try:
        report = evaluate(gt, read_answer(args.pred))
    except (OSError, ValueError, ArithmeticError, TypeError, RecursionError, MemoryError):
        report = {'reward': 0, 'error': 'Missing or invalid answer file.'}
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    args.reward.write_text(f"{report['reward']}\n")


if __name__ == '__main__':
    main()
