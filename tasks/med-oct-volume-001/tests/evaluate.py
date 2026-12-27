#!/usr/bin/env python3
"""Binary OCT grading with point localization on the submitted slice."""
import argparse
import json
from pathlib import Path

from PIL import Image


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key != key.strip() or key.strip() in obj:
            raise ValueError('noncanonical or repeated key')
        obj[key] = value
    return obj


def invalid_number(token):
    raise ValueError('expected an integer literal')


def read_answer(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 1048576:
        raise ValueError('missing or oversized answer')
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object,
                      parse_float=invalid_number, parse_constant=invalid_number)


def fields(obj, keys):
    return type(obj) is dict and obj.keys() == set(keys)


def hit(point, mask_path, radius):
    if type(point) is not list or len(point) != 2 or any(type(v) is not int for v in point):
        return False
    x, y = point
    if not (0 <= x < 1024 and 0 <= y < 496):
        return False
    # A disk dilation at a single point only needs the clipped local neighborhood.
    with Image.open(mask_path) as mask:
        for j in range(max(0, y-radius), min(mask.height, y+radius+1)):
            for i in range(max(0, x-radius), min(mask.width, x+radius+1)):
                if (i-x)**2 + (j-y)**2 <= radius**2 and mask.getpixel((i, j)):
                    return True
    return False


def grade(pred, gt, masks):
    answer = gt['answer']
    if not fields(pred, answer) or not fields(pred['volumes'], answer['volumes']):
        return ['schema']
    errors = []
    for rank in ('ranking_by_total_3d_fluid_desc', 'ranking_by_largest_3d_pocket_desc'):
        if pred[rank] != answer[rank]:
            errors.append(rank)
    for volume, expected in answer['volumes'].items():
        item = pred['volumes'][volume]
        if not fields(item, expected):
            errors.append(volume + '.schema')
            continue
        for key in ('central_slice_has_fluid', 'has_epiretinal_membrane', 'has_subretinal_material'):
            if item[key] is not expected[key]:
                errors.append(volume + '.' + key)
        z = item['peak_fluid_slice']
        if not (type(z) is int and 0 <= z <= 18 and
                abs(z - expected['peak_fluid_slice']) <= gt['peak_tolerance_slices']):
            errors.append(volume + '.peak_fluid_slice')
        elif not hit(item['fluid_point_xy'], masks/volume/f'slice_{z:02}.png', gt['dilation_radius_px']):
            errors.append(volume + '.fluid_point_xy')
        span = item['max_axial_fluid_span_px']
        if not (type(span) is int and 1 <= span <= 496 and
                abs(span - expected['max_axial_fluid_span_px']) <= gt['span_tolerance_px']):
            errors.append(volume + '.max_axial_fluid_span_px')
    return errors


def main():
    parser = argparse.ArgumentParser()
    for name in ('gt', 'pred', 'reward', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    gt = json.loads(args.gt.read_text(encoding='utf-8'))
    try:
        failures = grade(read_answer(args.pred), gt, args.gt.parent/'masks')
    except (ValueError, OSError, OverflowError, RecursionError):
        failures = ['missing or invalid input']
    reward = int(not failures)
    report = {'reward': reward, 'failures': failures}
    for path in (args.report, args.reward):
        path.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    args.reward.write_text(f'{reward}\n', encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
