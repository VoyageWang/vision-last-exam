"""Scanner leakage tests on decoded release files, with randomized-pair controls."""
import json
import wave
from pathlib import Path

import cv2
import numpy as np
from scipy import signal
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT/'environment/assets'
LAGS = np.arange(100,1801,5)/1000


def features():
    envelope, floor, rms = [], [], []
    for path in sorted(ASSETS.glob('*.wav')):
        with wave.open(str(path)) as src:
            x = np.frombuffer(src.readframes(src.getnframes()),'<i2').astype(float)
        power = abs(np.fft.rfft(x*np.hanning(len(x))))**2
        hz = np.fft.rfftfreq(len(x),1/44100)
        outside = (hz<750) | (hz>3200)
        assert power[outside].sum()/power.sum()<1e-5, path
        # 450 Hz modulation sampling. Omit Hilbert transform boundary transients.
        envelope.append(abs(signal.hilbert(x)).reshape(-1,98).mean(1)[5:-5])
        windows = np.lib.stride_tricks.sliding_window_view(x,882)[::98]
        spec = abs(np.fft.rfft(windows*np.hanning(882),1764))[:,30:129]
        floor.append(np.log(np.median(spec,axis=1)))
        rms.append(np.sqrt(np.mean(windows**2,axis=1)))
    means, diffs = [], []
    for path in sorted(ASSETS.glob('*.mp4')):
        cap = cv2.VideoCapture(str(path))
        stack = []
        while True:
            ok,img = cap.read()
            if not ok:
                break
            stack.append(img[:,:,1])
        cap.release()
        frames = np.stack(stack).astype(float)
        means.append(frames.mean((1,2)))
        diffs.append(abs(np.diff(frames,axis=0)).mean((1,2)))
    return tuple(map(np.array,(envelope,floor,rms,means,diffs)))


def tapered(x):
    return signal.detrend(x)*np.hanning(x.shape[1])


def line_test(name,x,fs):
    # Equal trace weights; compare a candidate line with its two flanks.
    # Retain the individual spectra for the time-domain periodicity check.
    y = tapered(x)
    power = abs(np.fft.rfft(y,n=fs*100))**2
    power /= power.sum(1,keepdims=True)
    f = np.arange(power.shape[1])/100
    frequencies = {3.09, 1/.3225}
    for base in (3.09, 15.43/5, 1/.3225):
        frequencies.update(np.arange(base,fs/2,base))
    centers = np.array(sorted(frequencies))
    def level(hz):
        d = np.abs(f-hz)
        local = power[:,d<=.06].mean(axis=1)
        flank = power[:,(d>=.45)&(d<=1.1)].mean(axis=1)
        return 10*np.log10(np.mean(local/flank))
    levels = np.array([level(h) for h in centers])
    # For the 16 Hz movies, 15.43 Hz aliases into natural slow motion;
    # test phase locking there, not spectral height against the DC bin.
    print(f'{name}: 3.09 Hz {level(3.09):+.2f} dB, '
          + (f'15.43 Hz {level(15.43):+.2f} dB, ' if fs>32 else '')
          + f'max harmonic {levels.max():+.2f} dB at {centers[levels.argmax()]:.2f} Hz')
    assert np.max(levels)<6, 'scanner line more than 6 dB above neighboring bands'
    if fs>32:
        # Remove smooth glide/gain trends before looking for a repeating pulse.
        hp = signal.sosfiltfilt(signal.butter(4,8,fs=fs,btype='highpass',output='sos'),x)
        hp = tapered(hp)
        ac = np.fft.irfft(abs(np.fft.rfft(hp,n=4096))**2,n=4096)
        ac = (ac/ac[:,:1]).mean(0)
        values = [ac[round(fs*period)] for period in (.0645,.3225)]
        print('  residual autocorrelation 64.5 / 322.5 ms:', np.round(values,4))
        assert max(map(abs,values))<.25


def phases(x,fs,start,freq):
    times = start+np.arange(x.shape[1])/fs
    # Exact-frequency DTFT, including aliases on the actual frame grid.
    b = tapered(x) @ np.exp(-2j*np.pi*times[:,None]*freq)
    return b / np.maximum(abs(b),1e-12)


def cross_spectra(features,freq):
    env,floor,_,means,diffs = features
    audio = [phases(env,450,5.5/450,freq), phases(floor,450,.01,freq)]
    video = [phases(means,16,0,freq), phases(diffs,16,.5/16,freq)]
    return np.stack([v.conj()[:,None,:]*a[None,:,:] for a in audio for v in video])


def scanner_scores(traces):
    # Phase-only correlation across both video traces and the envelope.
    # Include the 5-view clock and its first ten multiples through 2*TR rate.
    freq = np.arange(1,11)/.3225
    cross = cross_spectra(traces,freq)[:2].mean(0)
    phasors = np.exp(-2j*np.pi*LAGS[:,None]*freq)
    return (cross @ phasors.T).real.transpose(0,2,1)/len(freq)


def locked(sc,offsets,cols,freq):
    aligned = sc[:,np.arange(len(cols)),cols,:]*np.exp(-2j*np.pi*offsets[:,None]*freq)
    return np.abs(aligned.mean(1)).max()


def main():
    traces = features()
    for name,x,fs in zip(('envelope','spectral floor','RMS','pixel mean','frame difference'),
                         traces,(450,450,450,16,16)):
        line_test(name,x,fs)
    score = scanner_scores(traces)
    pred = linear_sum_assignment(score.max(1),maximize=True)[1]
    # Only the post-prediction tests below use the labels.
    truth = json.loads((ROOT/'tests/gt.json').read_text())
    rows = [truth[k] for k in sorted(truth)]
    ids = np.array([int(r['audio_id'][-2:])-1 for r in rows])
    offsets = np.array([r['audio_offset_sec'] for r in rows])
    targets = np.array([3.09,15.43])
    periods = 1/np.array([.3225,.0645])
    all_freq = np.unique(np.r_[targets, periods, np.arange(1,11)/.3225,
                               15.43/np.arange(2,16),3.09/np.arange(2,8)])
    for name,freq in [('nominal',targets), ('periods',periods), ('family',all_freq)]:
        cross = cross_spectra(traces,freq)
        observed = locked(cross,offsets,ids,freq)
        rng = np.random.default_rng(453)
        null = np.array([locked(cross,offsets,rng.permutation(ids),freq) for _ in range(4999)])
        p = (1+(null>=observed).sum())/5000
        print(f'{name}: max phase locking={observed:.4f}, permutation p={p:.4f}')
        assert p>=.05
    print(f'scanner-only matches={sum(ids==pred)}/12')
    assert not np.any(pred==ids)


if __name__=='__main__':
    main()
