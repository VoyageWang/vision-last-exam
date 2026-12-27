#!/usr/bin/env python3
"""Binary verifier for open-set audiovisual matching, calibration and localization."""
import argparse
import json
import math
import os
import stat
from pathlib import Path


ROTATIONS = 'room_mic_rotation_matrix'
MAX_BYTES = 1 << 20


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if not key.strip() or key != key.strip() or key in obj:
            raise ValueError('blank, duplicate or padded JSON key')
        obj[key] = value
    return obj


def reject_constant(token):
    raise ValueError('non-finite JSON constant')


def prediction(path):
    # Validate the opened descriptor, without following a link or blocking on a FIFO.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('expected a regular answer.json file')
        if info.st_size > MAX_BYTES:
            raise ValueError('answer exceeds 1 MiB')
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('answer exceeds 1 MiB')
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def keys(obj, target):
    if not isinstance(obj, dict) or obj.keys() != target.keys():
        raise ValueError('incorrect object type or key set')


def number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError('expected a finite number in range')
    return float(value)


def spherical(source, target):
    keys(source, target)
    az = number(source['azimuth_deg'], -180, 180)
    if az == -180:
        raise ValueError('use +180 at the seam')
    da = math.radians(az - target['azimuth_deg'])
    e = math.radians(number(source['elevation_deg'], -90, 90))
    f = math.radians(target['elevation_deg'])
    hav = math.sin((e-f)/2)**2 + math.cos(e)*math.cos(f)*math.sin(da/2)**2
    return math.degrees(2*math.asin(math.sqrt(min(1.0, max(0.0, hav)))))


def within(error, limit, eps):
    # Account only for floating-point operations at inclusive boundaries.
    return error <= limit or math.isclose(error, limit, abs_tol=eps, rel_tol=0)


def rotation(matrix, target):
    if not isinstance(matrix, list) or len(matrix) != 3 or any(
            not isinstance(row, list) or len(row) != 3 for row in matrix):
        raise ValueError('expected a 3x3 rotation matrix')
    # The Gram tolerance implies |entry| <= sqrt(1.001); bound before products.
    r = [[number(x, -1.001, 1.001) for x in row] for row in matrix]
    idx = range(3)
    gram = [[sum(r[k][i]*r[k][j] for k in idx) for j in idx] for i in idx]
    orth = math.sqrt(sum((gram[i][j] - (i == j))**2 for i in idx for j in idx))
    (a,b,c), (d,e,f), (g,h,i) = r
    det = a*(e*i-f*h) - b*(d*i-f*g) + c*(d*h-e*g)
    trace = math.fsum(r[j][k]*target[j][k] for j in idx for k in idx)
    angle = math.degrees(math.acos(min(1.0, max(-1.0, (trace-1)/2))))
    ok = within(orth, 1e-3, 1e-15) and det > 0 and within(angle, 5.5, 1e-12)
    return dict(orthogonality_error=orth, determinant=det, rotation_error_deg=angle, passed=ok)


def score(answer, gt):
    keys(answer, gt)
    for key in (ROTATIONS, 'videos'):
        keys(answer[key], gt[key])
    rooms = {room: rotation(answer[ROTATIONS][room], target)
             for room, target in gt[ROTATIONS].items()}
    passed = all(r['passed'] for r in rooms.values())
    pool_size = len(gt['videos']) + 6
    unused = {f'audio_{i:02d}.wav' for i in range(1, pool_size+1)}
    details = {}
    for name, target in gt['videos'].items():
        row = answer['videos'][name]
        keys(row, target)
        if not isinstance(row['audio'], str) or row['audio'] not in unused:
            raise ValueError('expected distinct WAVs from the audio pool')
        unused.remove(row['audio'])
        if not isinstance(row['room_id'], str) or row['room_id'] not in rooms:
            raise ValueError('invalid room_id')
        if type(row['video_hflipped']) is not bool:
            raise ValueError('video_hflipped must be boolean')
        labels = {key: row[key] == target[key] for key in ('audio', 'room_id', 'video_hflipped')}
        scale = number(row['scale_factor'], .78, 1.26)
        x = number(row['crop_x0'], 0, 1920)
        y = number(row['crop_y0'], 0, 960 - 192/scale)
        onset = number(row['bell_onset_sec'], 0, 4.5)
        if x == 1920 or onset == 4.5:
            raise ValueError('expected crop_x0 < 1920 and bell_onset_sec < 4.5')
        dx = abs(x - target['crop_x0'])
        dx = min(dx, 1920-dx)
        dy = abs(y - target['crop_y0'])
        ds = abs(scale - target['scale_factor'])
        dt = abs(onset - target['bell_onset_sec'])
        offset = abs(number(row['audio_offset_sec'], .20, 1.40) - target['audio_offset_sec'])
        errors = {s: spherical(row[s], target[s]) for s in ('bell', 'fan')}
        ok = (all(labels.values()) and within(dx, 4, 5e-13) and within(dy, 4, 2e-13)
              and within(ds, .025, 1e-15) and within(dt, .15, 1e-15)
              and within(offset, .08, 1e-15)
              and all(within(err, 10, 1e-12) for err in errors.values()))
        details[name] = dict(correct=labels, crop_error_px=[dx, dy], scale_error=ds,
                             offset_error_sec=offset, onset_error_sec=dt,
                             angular_error_deg=errors, passed=ok)
        passed = passed and ok
    return dict(reward=int(passed), rooms=rooms, videos=details)


def main():
    parser = argparse.ArgumentParser()
    for flag in ('gt', 'pred', 'reward', 'report'):
        parser.add_argument('--'+flag, type=Path, required=True)
    args = parser.parse_args()
    gt = json.loads(args.gt.read_text())
    try:
        result = score(prediction(args.pred), gt)
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        result = {'reward': 0, 'error': str(exc)[:240]}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.reward.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    args.reward.write_text(str(result['reward']) + '\n')


if __name__ == '__main__':
    main()
