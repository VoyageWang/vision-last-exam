"""v2 offline authoring. Pass isolated continuous-run video and audio directories."""
import argparse
import json
import random
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np
from scipy import signal, ndimage

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'environment/assets'
SR = 44100
# Each run has a single pre-cut clock from calibrate.py (scale, intercept).
CLOCK = {1: (1.0061, .36), 4: (1.0052, .38), 6: (1.0056, .39)}
# (subject, WAV start, relative displacement), in centiseconds.
CUTS = [(1,8930,40), (1,3030,22), (6,5195,69), (6,813,67), (1,8375,171),
        (4,7711,136), (4,5124,48), (4,8641,74), (1,7339,20), (4,5798,18),
        (4,6545,128), (6,8939,158), (6,4533,None), (4,2884,None), (4,1440,None),
        (4,4350,None), (1,1344,None), (1,1720,None), (6,8128,None), (6,7250,None),
        (6,1377,None), (4,2038,None)]


def clean_audio(samples, start):
    # Filter real samples with guards; a moving passband removes off-ridge
    # scanner noise. Translation is undone before exporting the waveform.
    x = samples[(start-30)*441:(start+270)*441].astype(float)
    band = signal.butter(12, [750,3200], fs=SR, btype='bandpass', output='sos')
    x = signal.sosfiltfilt(band, x)
    windows = np.lib.stride_tricks.sliding_window_view(x,1764)[::441]
    mag = abs(np.fft.rfft(windows*np.hanning(1764),4410))[:,85:291]
    # Constrain frame-to-frame displacement to avoid transient scanner lines.
    score = np.log(np.maximum(mag, 1))
    prev = np.empty_like(score, dtype=int)
    bins = np.arange(score.shape[1])
    cost = .035*(bins[:,None]-bins[None,:])**2
    for i in range(1,len(score)):
        transition = score[i-1] - cost
        prev[i] = transition.argmax(1)
        score[i] += transition.max(1)
    track = [score[-1].argmax()]
    for i in range(len(score)-1,0,-1):
        track.append(prev[i,track[-1]])
    ridge = ndimage.gaussian_filter1d((np.array(track[::-1])+85)*10., 1.2)
    carrier = np.interp(np.arange(len(x))/441, np.arange(len(ridge))+2, ridge)
    mixer = np.exp(-2j*np.pi*np.cumsum(carrier)/SR)
    base = signal.hilbert(x)*mixer
    low = signal.butter(8, 60, fs=SR, output='sos')
    filtered = signal.sosfiltfilt(low, base)
    # Slow gain only: retain natural stresses without pulse-synchronous AM.
    level = np.abs(filtered)
    slow = ndimage.gaussian_filter1d(np.log(level[::441]+1), 20)
    target = np.exp(.35*np.interp(np.arange(len(x))/441, np.arange(len(slow)), slow))
    y = (filtered*mixer.conj()).real * target / np.maximum(level, 1e-6)
    y = signal.sosfiltfilt(band,y)[30*441:-30*441]
    return np.rint(y*(3600/np.sqrt(np.mean(y*y))))


def audio(path, source, start):
    y = clean_audio(source,start)
    assert len(y)==105840 and abs(y).max()<32767
    with wave.open(str(path),'wb') as out:
        out.setparams((1,2,SR,0,'NONE','not compressed'))
        out.writeframes(y.astype('<i2').tobytes())
    # Integer moving sums give the earliest exact maximum, including plateaus.
    bins = []
    for i in range(237):
        window = y[441*i:441*i+1764]*np.hanning(1764)
        mag = abs(np.fft.rfft(window,4410))
        bins.append(90+np.argmax(mag[90:281]))
    return int(np.argmax(np.convolve(bins,np.ones(13,dtype=int),'valid'))) + 8


def prepare(avi):
    cap = cv2.VideoCapture(str(avi))
    rate = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        frames.append(img[82:130,96:144,1].copy())
    cap.release()
    x = np.stack(frames).astype(float)
    x = (x-x.mean((1,2),keepdims=True))/x.std((1,2),keepdims=True)
    x = ndimage.gaussian_filter1d(x,.65,axis=0)
    # FIR stopband covers both non-DC five-view harmonics. No filtering
    # across clip boundaries: operate once on the continuous acquisition.
    fir = signal.firwin(63,2.25,fs=rate,window=('kaiser',7))
    padded = np.pad(x,((48,48),(0,0),(0,0)),mode='reflect')
    return signal.fftconvolve(padded,fir[:,None,None],axes=0,mode='same'), rate


def render(run, subject, start, rng):
    x,rate = run
    slope,intercept = CLOCK[subject]
    pos = ((start/100+np.arange(72)/16)*slope-intercept)*rate + 48
    # Windowed sinc avoids the raw-frame phase beat of linear interpolation.
    indices = pos.astype(int)[:,None]+np.arange(-12,14)
    dt = pos[:,None]-indices
    weights = np.sinc(dt)*np.kaiser(26,10)
    weights /= weights.sum(1,keepdims=True)
    seq = np.einsum('ij,ijhw->ihw', weights, x[indices])
    angle = rng.uniform(-180,180)
    mirror = rng.choice([True,False])
    dx,dy = rng.uniform(-6,6),rng.uniform(-6,6)
    gamma,contrast = rng.uniform(.88,1.12),rng.uniform(.91,1.09)
    if mirror:
        seq = seq[:,:,::-1]
    matrix = cv2.getRotationMatrix2D((23.5,23.5),angle,1.)
    matrix[:,2] += [12+dx/3,12+dy/3]
    seq = np.clip((seq*42+100)/255,.01,1)**gamma * 255
    seq = (seq-100)*contrast+100
    images = [cv2.warpAffine(img,matrix,(72,72),flags=cv2.INTER_LINEAR,
                             borderValue=32) for img in seq]
    return np.clip(np.rint(images),0,255).astype('uint8').repeat(3,1).repeat(3,2)


def encode(path, images):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray',
                    '-s', '216x216', '-r', '16', '-i', '-', '-an', '-map_metadata', '-1',
                    '-map_chapters', '-1', '-c:v', 'libx264', '-qp', '0', '-threads', '1',
                    '-bsf:v', 'filter_units=remove_types=6', '-fflags', '+bitexact',
                    '-flags:v', '+bitexact', '-metadata:s:v:0', 'handler_name=',
                    '-metadata:s:v:0', 'encoder=', str(path)], input=images.tobytes(), check=True)
    # FFmpeg writes an empty udta/meta even in bitexact mode. The terminal
    # moov follows mdat, so dropping its last child leaves media offsets intact.
    data = path.read_bytes()
    moov = data.rindex(b'moov') - 4
    udta = data.rindex(b'udta') - 4
    assert moov < udta and data[udta+12:udta+16] == b'meta'
    for box in (moov, udta):
        assert box + int.from_bytes(data[box:box+4], 'big') == len(data)
    header = data[moov+4:udta]
    for label in (b'VideoHandler', b'Lavc libx264'):
        header = header.replace(label, bytes(len(label)))
    path.write_bytes(data[:moov] + (udta-moov).to_bytes(4, 'big') + header)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('videos', type=Path)
    parser.add_argument('sounds', type=Path)
    args = parser.parse_args()
    order = random.Random(243157)
    # Independent pose seeds. Second draws for two YuNet-rejected views.
    pose_seeds = [1247+100*i+int(i in (8,10)) for i in range(1,13)]
    sounds = CUTS.copy()
    movies = [row for row in CUTS if row[2] is not None]
    order.shuffle(sounds)
    order.shuffle(movies)
    labels = {}
    for subject in CLOCK:
        starts = sorted(t for n,t,_ in sounds if n==subject)
        assert min(np.diff(starts))>=240
        with wave.open(str(args.sounds/f'S{subject}_whis_cont_mc.wav')) as src:
            assert src.getparams()[:3]==(1,2,SR)
            samples = np.frombuffer(src.readframes(src.getnframes()),'<i2')
        for i,(n,start,offset) in enumerate(sounds,1):
            if n!=subject:
                continue
            aid = f'audio_{i:02}'
            apex = audio(ASSETS/(aid+'.wav'),samples,start)
            if offset is not None:
                assert 20 < apex < 220
                labels[n,start] = dict(audio_id=aid,audio_offset_sec=offset/100,
                                       peak_pitch_time_sec=(apex+offset)/100)
    runs = {n:prepare(args.videos/f'S{n}_whis_cont_av.avi') for n in CLOCK}
    gt = {}
    for i,(n,start,offset) in enumerate(movies,1):
        cid = f'clip_{i:02}'
        images = render(runs[n],n,start-offset,random.Random(pose_seeds[i-1]))
        encode(ASSETS/(cid+'.mp4'),images)
        gt[cid] = labels[n,start]
    (ROOT/'tests/gt.json').write_text(json.dumps(gt,indent=2)+'\n')


if __name__=='__main__':
    main()
