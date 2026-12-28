"""Estimate one session clock before choosing cuts. No clip identities are used."""
import sys
import wave

import cv2
import numpy as np


def standardize(x):
    return (x-x.mean(-1,keepdims=True))/x.std(-1,keepdims=True)


def clock(avi, wav):
    with wave.open(wav) as src:
        pcm = np.frombuffer(src.readframes(src.getnframes()), '<i2') / 32768.
    windows = np.lib.stride_tricks.sliding_window_view(pcm, 1764)[::441]
    # Keep only the strongest whistle-band bin and its magnitude per window.
    values = []
    for chunk in np.array_split(windows, 50):
        spec = abs(np.fft.rfft(chunk*np.hanning(1764), 4096))[:,80:270]
        values.append(np.stack(((spec.argmax(1)+80)*44100/4096, spec.max(1))))
    freq, magnitude = np.hstack(values)
    voiced = (magnitude>.5) & (freq<2750)
    t = np.arange(len(freq))/100 + .02
    freq = np.interp(t, t[voiced], freq[voiced])
    cap = cv2.VideoCapture(avi)
    rate = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f[93:118,96:133,1].flatten())
    cap.release()
    a = np.array(frames, dtype=np.float32)
    a -= a.mean(0)
    g = a @ np.linalg.eigh(a.T@a)[1][:,-1]
    vt = np.arange(len(g))/rate
    g *= np.sign(np.corrcoef(g,np.interp(vt,t,freq))[0,1])
    xy = []
    lags = np.arange(-.5,.501,.005)
    for z in np.arange(4,94,3):
        k = (t>=z) & (t<z+3) & voiced
        if k.sum()<160:
            continue
        shifted = np.interp(t[k]-lags[:,None],vt,g)
        cr = standardize(shifted) @ standardize(freq[k])/k.sum()
        if cr.max()>.92:
            xy.append([t[k].mean(),lags[cr.argmax()]])
    x,y = np.array(xy).T
    i,j = np.triu_indices(len(x),1)
    slope = np.median((y[i]-y[j])/(x[i]-x[j]))
    intercept = np.median(y-slope*x)
    print(f'{len(x)} windows; audio minus video = {intercept:.6f} {slope:+.7f} * audio time')
    print(f'AVI seconds = {1-slope:.4f} * aligned seconds - {intercept:.2f}')


if __name__ == '__main__':
    clock(*sys.argv[1:])
