"""Use the task environment. Privileged area controls never enter the solver."""
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

import cv2
import numpy as np

root = Path(__file__).resolve().parents[1]
assets = root / 'environment/assets'
verifier = runpy.run_path(root / 'tests/evaluate.py')
truth = verifier['parse']((root / 'tests/gt.json').read_text())
areas = json.loads((root / 'authoring/areas.json').read_text())
classes = ('single', 'multiple', 'band')


def grade(name, prediction):
    with tempfile.TemporaryDirectory() as location:
        path = Path(location)
        (path/'assets').symlink_to(assets, target_is_directory=True)
        data = json.dumps(prediction)
        (path/'answer.json').write_text(data)
        env = dict(os.environ, VLE_WORKSPACE_DIR=location, VLE_LOG_DIR=location, VLE_PYTHON=sys.executable)
        subprocess.run(['bash', str(root/'tests/test.sh')], check=True, env=env)
        answer = verifier['parse'](data)
        correct = 0
        for key, targets in truth.items():
            im = cv2.imread(str(assets/(key+'.png')), -1)
            correct += verifier['field_ok'](answer[key], targets, im.shape[::-1])
        print(name, 'fields', correct, 'objects', sum(map(len, prediction.values())),
              'reward', (path/'reward.txt').read_text().strip())


grade('empty', {key: [] for key in truth})
for q in (99, 99.5, 99.9):
    prediction = {}
    for key in truth:
        im = cv2.imread(str(assets/(key+'.png')), -1)
        binary = (im > np.percentile(im, q)).astype(np.uint8)
        _, _, stats, centers = cv2.connectedComponentsWithStats(binary)
        prediction[key] = [dict(x=float(x), y=float(y), kind='single' if n < 30 else 'band')
                           for (x,y), n in zip(centers[1:], stats[1:,-1]) if 4 <= n <= 500]
    grade(f'hottest {100-q:.1f}%', prediction)

# Fit the best two size cuts and class order even on the evaluation targets.
observations = sorted((area, k, i, truth[k][i]['kind'])
                      for k, boxes in areas.items() for i, area in enumerate(boxes))
cuts = sorted(set(a for a, *_ in observations))
options = ((sum(order[int(a>x)+int(a>y)] == cls for a, _, _, cls in observations), x, y, order)
           for x, y in itertools.combinations(cuts, 2) for order in itertools.permutations(classes))
correct, lo, hi, order = max(options)
print('area class hits', correct, 'of', len(observations))
pred = {key: [] for key in truth}
for area, key, i, _ in observations:
    row = truth[key][i]
    pred[key].append(dict(x=float(row['x']), y=float(row['y']), kind=order[int(area>lo)+int(area>hi)]))
grade('area', pred)
