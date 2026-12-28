"""Offline attribution baselines. Pass the task root as argument."""
import json
from pathlib import Path
import runpy
import sys

import numpy as np

root = Path(sys.argv[1])
dec = runpy.run_path(str(root / 'solution/decode.py'))
ev = runpy.run_path(str(root / 'tests/evaluate.py'))
orders = dec['ORDERS']
methods = {s: {} for s in ('text', 'mono', 'brightness', 'global', 'rms_corr', 'local')}
traces = {}


def bind(flow, events):
    return orders[dec['binding'](flow, events).argmax()]


def rms_order(flow, events, sound):
    times = (np.arange(9) + .5) * dec['STEP']
    rms = np.sqrt(np.mean(sound[:333*48].reshape(-1, 48)**2, axis=1))
    envelope = np.convolve(rms, np.ones(25)/25, mode='same')
    scores = []
    for lead in range(-30, 81, 5):
        u = times + lead
        templates = [np.exp(-.5*((u-t)/27)**2) * np.interp(u+20, np.arange(len(rms)), envelope)
                     for t, _ in events]
        corr = np.corrcoef(np.vstack([flow, templates]))[:4, 4:]
        scores.append(corr[orders, np.arange(4)].sum(axis=1))
    return orders[np.max(scores, axis=0).argmax()]


def brightness_order(panels, events, sound):
    # Rank each attack by its upper-harmonic fraction and match to image luma.
    ratios = []
    for ms, pitch in events:
        start = (ms+10)*48
        segment = sound[start:start+1920]
        mag = np.abs(np.fft.rfft(segment*np.hanning(len(segment)), n=8192))
        f = 440 * 2**((pitch-69)/12)
        bins = np.rint(np.arange(1, 9)*f*8192/48000).astype(int)
        peaks = mag[bins[:, None] + np.arange(-3, 4)].max(axis=1)
        ratios.append(peaks[3:].sum() / peaks.sum())
    return np.argsort([p.mean() for p in panels])[np.argsort(np.argsort(ratios))]


for key, panels, audio in dec['trials'](root/'environment/assets/duet.mp4'):
    notes = dec['attacks'](audio)
    global_motion = [np.abs(np.diff(p.astype(float),axis=0)).mean((1,2)) for p in panels]
    traces[key] = global_motion
    methods['text'][key] = dec['answer']([(80,60), (130,62), (180,64), (230,67)], range(4))
    methods['mono'][key] = dec['answer'](notes, np.argsort(np.argsort([m for t,m in notes])))
    methods['brightness'][key] = dec['answer'](notes, brightness_order(panels, notes, audio))
    methods['global'][key] = dec['answer'](notes, bind(global_motion, notes))
    methods['rms_corr'][key] = dec['answer'](notes, rms_order(global_motion, notes, audio))
    methods['local'][key] = dec['answer'](notes, bind([dec['motion'](p) for p in panels], notes))

# Privileged control, deliberately supplying the official note times and pitches.
gt = json.loads((root/'tests/gt.json').read_text())
methods['global_exact_times'] = {}
for key, ref in gt.items():
    notes = list(zip(ref['ms'], ref['midi']))
    methods['global_exact_times'][key] = dec['answer'](notes, bind(traces[key], notes))
for name, pred in methods.items():
    count = sum(ev['correct'](pred[k], gt[k]) for k in gt)
    panels = sum(a == b for k in gt for a,b in zip(pred[k]['panels'], gt[k]['panels']))
    print(name, 'panels', panels, 'trials', count, 'reward', int(count == len(gt)))
