"""Inside the task image, mount the task at /task:ro; run python -I /task/authoring/ablate.py."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import wave

import cv2
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT/'environment/assets'
SCANNER = runpy.run_path(str(ROOT/'authoring/audit_scanner.py'))
LAGS = SCANNER['LAGS']
T = np.arange(237)/100+.02


def z(x):
    return (x-x.mean(-1,keepdims=True))/x.std(-1,keepdims=True).clip(1e-9)


def features():
    tracks, peaks, rms = [], [], []
    for path in sorted(ASSETS.glob('*.wav')):
        with wave.open(str(path)) as src:
            x = np.frombuffer(src.readframes(src.getnframes()),'<i2').astype(float)
        win = np.lib.stride_tricks.sliding_window_view(x,1764)[::441]
        rms.append(np.sqrt(np.mean(win**2,axis=1)))
        bins = abs(np.fft.rfft(win*np.hanning(1764),4410))[:,90:281].argmax(1)+90
        peaks.append((np.convolve(bins,np.ones(13,dtype=int),'valid').argmax()+8)/100)
        tracks.append(gaussian_filter1d(bins.astype(float),5))
    clips, axes = [], []
    for path in sorted(ASSETS.glob('*.mp4')):
        cap = cv2.VideoCapture(str(path))
        frames = []
        while True:
            ok,img = cap.read()
            if not ok:
                break
            frames.append(cv2.resize(img[:,:,1],(72,72),interpolation=cv2.INTER_AREA))
        cap.release()
        x = np.stack(frames).reshape(len(frames),-1).astype(float)
        x -= x.mean(0)
        clips.append(x)
        axis = np.linalg.eigh(x @ x.T)[1][:,-1]
        xy = np.indices((72,72)).reshape(2,-1).T
        radius = np.linalg.norm(xy-xy[x.std(0)>1].mean(0),axis=1)
        axes.append(axis*np.sign((x.T @ axis) @ radius))
    # Per-movie centering removes fixed pose differences before pooling,
    # but there is no spatial registration or per-movie loading here.
    x = np.concatenate(clips)
    pooled = np.linalg.eigh(x @ x.T)[1][:,-1]
    pooled *= np.sign(pooled @ x.reshape(len(x),72,72)[:,:,:30].mean((1,2)))
    return np.array(tracks), peaks, np.array(rms), pooled.reshape(len(clips),-1), np.array(axes)


def scores(visual, acoustic, slopes=True):
    out = []
    for v in visual:
        clock = (np.arange(len(v))+(.5 if len(v)==71 else 0))/16
        m = CubicSpline(clock,v)(T+LAGS[:,None])
        level = z(m) @ z(acoustic).T/len(T)
        if slopes:
            slopes_v = z(m[:,32:]-m[:,:-32])
            slopes_a = z(acoustic[:,32:]-acoustic[:,:-32])
            level = .75*level + .25*(slopes_v @ slopes_a.T)/(len(T)-32)
        out.append(level)
    return np.stack(out)


def predict(s, peaks, greedy=False):
    best = s.max(1)
    ids = best.argmax(1) if greedy else linear_sum_assignment(best,maximize=True)[1]
    answer = {}
    for i,j in enumerate(ids):
        offset = float(LAGS[s[i,:,j].argmax()])
        answer[f'clip_{i+1:02}'] = dict(audio_id=f'audio_{j+1:02}', audio_offset_sec=offset,
                                       peak_pitch_time_sec=round(float(peaks[j])+offset,3))
    return answer


def verify(name, pred, max_correct, expected=0):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p/'answer.json').write_text(json.dumps(pred))
        subprocess.run(['bash',ROOT/'tests/test.sh'],check=True,
                       env={**os.environ,'VLE_WORKSPACE_DIR':d,'VLE_LOG_DIR':d})
        report = json.loads((p/'report.json').read_text())
        errors = report['errors_by_clip']
        correct = sum('wrong match' not in item for item in errors.values())
        print(f'{name}: matches={correct}/12 reward={report["reward"]}')
        assert correct<=max_correct and report['reward']==expected
        assert (p/'reward.txt').read_text().strip()==str(expected)


if __name__=='__main__':
    pitch, peaks, rms, pooled, oriented = features()
    traces = SCANNER['features']()
    envelope = scores(traces[-1],rms,False)
    verify('global frame difference vs RMS',predict(envelope,peaks),0)
    verify('absolute difference vs RMS',predict(abs(envelope),peaks),0)
    verify('scanner phase vs envelope',predict(SCANNER['scanner_scores'](traces),peaks),0)
    verify('unaligned pooled pixels',predict(scores(pooled,pitch),peaks),3)
    combined = scores(oriented,pitch)
    verify('greedy tongue vs pitch',predict(combined,peaks,greedy=True),11)
    verify('joint tongue vs pitch',predict(combined,peaks),12,1)
    subprocess.run(['bash',ROOT/'solution/solve.sh'],check=True)
    official = json.loads(Path('/workspace/answer.json').read_text())
    assert official==predict(combined,peaks)
    verify('actual solve.sh',official,12,1)
