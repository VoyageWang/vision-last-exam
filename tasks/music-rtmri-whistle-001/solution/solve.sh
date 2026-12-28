#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -I - <<'PY'
from pathlib import Path
import json
import wave
import cv2
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment

root = Path('/workspace/assets')
videos = sorted(root.glob('clip_*.mp4'))
wavs = sorted(root.glob('audio_*.wav'))
cv2.setNumThreads(1)


def tongue(path):
    cap = cv2.VideoCapture(str(path))
    rate = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        frames.append(cv2.resize(img[:,:,1],(72,72),interpolation=cv2.INTER_AREA))
    cap.release()
    frames = np.stack(frames).astype(float)
    X = frames.reshape(len(frames),-1)
    X -= X.mean(0)
    # Fit a displacement mode in this clip's own coordinate system. The
    # two lobes of its loading mark advancing and receding tissue. Orient
    # the mode toward filling the peripheral rather than central airspace:
    # the anterior constriction is farther from the oral crop center.
    motion = np.linalg.eigh(X @ X.T)[1][:,-1]
    loading = X.T @ motion
    xy = np.indices(frames.shape[1:]).reshape(2,-1).T
    center = xy[X.std(0) > 1].mean(0)
    radius = np.linalg.norm(xy-center, axis=1)
    motion *= np.sign(loading @ radius)
    return CubicSpline(np.arange(len(frames))/rate, motion)


def pitch(path):
    with wave.open(str(path)) as src:
        rate = src.getframerate()
        x = np.frombuffer(src.readframes(src.getnframes()),'<i2').astype(float)
    width, hop = round(.04*rate), round(.01*rate)
    frames = np.lib.stride_tricks.sliding_window_view(x,width)[::hop]
    spec = abs(np.fft.rfft(frames*np.hanning(width),n=round(rate/10)))
    bins = spec[:,90:281].argmax(1)+90
    centers = (np.arange(len(bins))*hop+width/2)/rate
    peak = centers[np.convolve(bins,np.ones(13,dtype=int),'valid').argmax()+6]
    return centers, gaussian_filter1d(bins.astype(float),5), peak


def normalize(x):
    return (x-x.mean(-1,keepdims=True))/x.std(-1,keepdims=True).clip(1e-9)


def corr(x,y):
    return normalize(x) @ normalize(y).T / x.shape[-1]


times, tracks, peaks = zip(*(pitch(path) for path in wavs))
F = np.stack(tracks)
lags = np.arange(100,1801,5)/1000
scores = []
for path in videos:
    # Reduced front cavity -> raised resonance. Compare both levels and
    # slopes. Standardization removes anatomical and contrast differences.
    M = tongue(path)(times[0]+lags[:,None])
    scores.append(.75*corr(M,F) + .25*corr(M[:,32:]-M[:,:-32],F[:,32:]-F[:,:-32]))
S = np.stack(scores)
rows, cols = linear_sum_assignment(S.max(axis=1),maximize=True)
answer = {}
for i,j in zip(rows,cols):
    lag = float(lags[S[i,:,j].argmax()])
    answer[videos[i].stem] = dict(audio_id=wavs[j].stem,audio_offset_sec=lag,
                                  peak_pitch_time_sec=round(float(peaks[j])+lag,3))
Path('/workspace/answer.json').write_text(json.dumps(answer,indent=2)+'\n')
PY
