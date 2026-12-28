"""Bind four mono attacks to localized valve motions."""
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

STEP = 1001 / 30
SAMPLES = 16016
PANELS = ('TL', 'TR', 'BL', 'BR')
ORDERS = np.array(list(permutations(range(4))))
PITCHES = np.arange(53, 76)
GRID = PITCHES[:, None] + np.arange(-.4, .41, .1)
FREQ = 440 * 2 ** ((GRID - 69) / 12)
BINS = np.rint(FREQ[:, :, None] * np.arange(1, 9) * 4096 / 48000).astype(int)


def attacks(sound):
    # Positive change in a detunable harmonic comb, at 5 ms hops.
    times = np.arange(35, 296, 5)
    frames = sound[times[:, None] * 48 + np.arange(-960, 960)]
    mag = np.abs(np.fft.rfft(frames * np.hanning(1920), n=4096))
    power = np.sqrt(mag[:, BINS])
    gain = np.maximum(0, power[10:] - power[:-10]).sum(axis=-1).max(axis=-1)
    centers = times[5:-5]
    events = []
    for _ in range(4):
        t, p = np.unravel_index(gain.argmax(), gain.shape)
        events.append((int(centers[t]), int(PITCHES[p])))
        gain[abs(centers - centers[t]) < 30] = 0
        gain[:, p] = 0
    return sorted(events)


def motion(panel):
    # Remove common drift and retain localized peaks near the valve buttons.
    values = []
    for a, b in zip(panel[:-1], panel[1:]):
        flow = cv2.calcOpticalFlowFarneback(a, b, None, .5, 3, 13, 4, 5, 1.1, 0)
        roi = flow[6:94, :50]
        residual = roi - np.median(roi.reshape(-1, 2), axis=0)
        speed = np.sqrt((residual ** 2).sum(axis=2))
        values.append(np.percentile(speed, 96))
    return np.array(values)


def binding(traces, notes):
    times = (np.arange(len(traces[0])) + .5) * STEP
    kernel = np.exp(-.5 * ((times[None, :] - np.array(notes)[:, :1] + 30) / 27) ** 2)
    score = np.array(traces) @ kernel.T + .01
    return np.log(score[ORDERS, np.arange(4)]).sum(axis=1)


def answer(notes, order):
    return {'panels': [PANELS[i] for i in order],
            'midi': [n[1] for n in notes], 'ms': [n[0] for n in notes]}


def trials(path):
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path),
                                   '-f', 'f32le', '-ac', '1', '-ar', '48000', '-'])
    pcm = np.frombuffer(raw, '<f4')
    video = cv2.VideoCapture(str(path))
    for i in range(20):
        frames = [cv2.cvtColor(video.read()[1], cv2.COLOR_BGR2GRAY) for _ in range(10)]
        panels = [p for row in np.split(np.array(frames), 2, axis=1) for p in np.split(row, 2, axis=2)]
        yield f'{i+1:02d}', panels, pcm[i*SAMPLES:(i+1)*SAMPLES]
    video.release()


if __name__ == '__main__':
    root = Path(sys.argv[1])
    result = {}
    for key, panels, audio in trials(root / 'assets' / 'duet.mp4'):
        notes = attacks(audio)
        scores = binding([motion(p) for p in panels], notes)
        result[key] = answer(notes, ORDERS[scores.argmax()])
    (root / 'answer.json').write_text(json.dumps(result) + '\n')
