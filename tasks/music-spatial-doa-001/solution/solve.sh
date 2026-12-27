#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
workspace="${VLE_WORKSPACE_DIR:-/workspace}"
"${VLE_PYTHON:-python3}" -I - --assets "$workspace/assets" --out "$workspace/answer.json" <<'PYTHON'
#!/usr/bin/env python3
"""Blind registration, open-set temporal association and SO(3) calibration."""
import argparse
import json
import wave
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

FPS = 29.97
RATE = 24000
cv2.setNumThreads(1)


def contrast(image):
    image = image.astype('f')
    def blur(x):
        return cv2.GaussianBlur(x, (0, 0), 4)
    hi = image - blur(image)
    return np.clip(hi / np.sqrt(blur(hi * hi) + 3), -2, 2)


def resize(image, scale):
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)


def match(ref, patch, rows=None):
    response = cv2.matchTemplate(ref, patch, cv2.TM_CCORR_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(response[:rows])
    return score, x, y


def register(image, refs):
    # Only the bottom of the view overlaps the reference. Work at half
    # resolution first, comparing local contrast rather than brightness.
    coarse = []
    for flip in (False, True):
        raw = image[:, ::-1] if flip else image
        for s in np.arange(.78, 1.265, .016):
            patch = resize(contrast(resize(raw, 1/s)), .5)[-34:]
            for room, (top, ref) in refs.items():
                score, x, y = match(resize(ref, .5), patch)
                coarse.append((score, s, 2*x, top + (y+len(patch))*2 - 192/s, room, flip))
    _, s, x, y, room, flip = max(coarse)
    top, ref = refs[room]
    raw = image[:, ::-1] if flip else image
    start = max(0, int(top-y)+10)
    left = max(x-36, 0)
    fine = []
    for scale in np.arange(max(.78, s-.072), min(1.261, s+.072), .002):
        patch = contrast(resize(raw, 1/scale))[start:-4, 4:-4]
        strip = ref[:, left:x+patch.shape[1]+36]
        if 15 <= len(patch) <= len(strip) and patch.shape[1] <= strip.shape[1]:
            score, u, v = match(strip, patch, 21)
            fine.append((score, scale, left+u-4, v+top-start))
    if not fine or max(fine)[0] < .32:
        # Small overlap: retry with a shorter template and no position prior.
        for scale in np.linspace(.78, 1.26, 121):
            patch = contrast(resize(raw, 1/scale))
            score, u, v = match(ref, patch[-48:-2, 3:-3])
            fine.append((score, scale, u-3, top+v+48-len(patch)))
    _, scale, x, y = max(fine)
    return dict(room_id=room, video_hflipped=flip, scale_factor=float(min(scale, 1.26)),
                crop_x0=x, crop_y0=y)


def read_views(assets):
    cal = json.loads((assets/'room_calibration.json').read_text())
    refs = {k: (v['ref_y0'], contrast(cv2.imread(str(assets/(k+'_ref.png')), 0)))
            for k, v in cal.items()}
    for path in sorted(assets.glob('video_*.mp4')):
        cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
        frames = np.array([cv2.cvtColor(cap.read()[1], cv2.COLOR_BGR2GRAY) for _ in range(90)])
        cap.release()
        reg = register(frames[::9].mean(0), refs)
        if reg['video_hflipped']:
            frames = frames[:, :, ::-1]
        yield path.name, reg, frames


def post(med, s):
    # Dark, thin support with bright flanks, then small dark dome to its right.
    cols = np.arange(24, 320-int(38*s))
    j = np.arange(120)[:, None]
    candidates = []
    for slope in np.arange(.01, .16, .01):
        i = cols - np.rint(slope*j).astype(int)
        shaft = np.maximum(0, 45-med[j, i].astype(float)).mean(0)
        score = shaft + .1*np.minimum(med[j, i-7], med[j, i+7]).mean(0)
        c = score.argmax()
        candidates.append((score[c], cols[c], slope))
    return max(candidates)


def audio_data(path):
    with wave.open(str(path)) as f:
        a = np.frombuffer(f.readframes(f.getnframes()), '<i2').reshape(-1, 4).astype(float)
    p = abs(np.fft.rfft(a[:, 0].reshape(-1, 1200)*np.hanning(1200)))**2
    hz = np.arange(p.shape[1])*20
    sel = (hz >= 3300) & (hz < 4400)
    peak = hz[np.argmax(p.mean(0)*sel)]
    line = p[:, abs(hz-peak)<=40].sum(1)
    tone = line > 50*np.median(p[:, sel], 1)
    sustained = np.flatnonzero(tone[:-3] & (np.convolve(tone, np.ones(4), 'valid')>=3))
    onset = .05*sustained[0] if len(sustained) else 0.
    return a, peak, onset


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n else np.array([1., 0., 0.])


def _stft(samples, n, hop):
    frames = np.lib.stride_tricks.sliding_window_view(samples, n, axis=0)[::hop]
    spec = np.fft.rfft(frames * np.hanning(n), axis=-1)
    return spec.transpose(0, 2, 1), np.fft.rfftfreq(n, 1 / 24000)


def _fan(samples, pk):
    # The fan is a persistent broadband source. Select quiet frames after
    # whitening out the typical spectrum, not simply the quietest PCM blocks.
    spec, hz = _stft(samples, 384, 96)

    def estimate(mask):
        x = spec[:, mask]
        e = np.maximum(np.sum(abs(x)**2, axis=2), 1e-12)
        activity = np.log1p(e / np.median(e, axis=0)).mean(axis=1)
        quiet = activity <= np.quantile(activity, .18)
        x = x[quiet] / np.sqrt(e[quiet, :, None])
        iv = 2 * (x[:, :, :1].conj() * x[:, :, 1:]).real
        # Average normalized spatial covariances, favoring plane-wave bins.
        # The dipole principal axis rejects isotropic reverberation; W fixes
        # its polarity. Unlike intensity alone, it is not pulled as easily
        # toward a second uncorrelated source.
        directness = np.linalg.norm(iv, axis=2)
        weighted = (x[:, :, 1:] * directness[:, :, None]).reshape(-1, 3)
        axis = np.linalg.eigh((weighted.conj().T @ weighted).real)[1][:, -1]
        intensity = _unit((iv * directness[:, :, None]**2).sum((0, 1)))
        if axis @ intensity < 0:
            axis = -axis
        return axis, intensity, np.linalg.norm(iv.mean((0, 1)))

    axis, _, coherence = estimate((hz >= 3800) & (hz <= 5600))
    if coherence >= .35:
        return axis
    # In a diffuse field pool more bandwidth for stability, excluding the
    # bell line. Regularize the weaker principal axis toward intensity.
    axis, intensity, _ = estimate((hz >= 1000) & (hz <= 7000) & (abs(hz - pk) > 300))
    return _unit(3 * axis + intensity)


def _bell(samples, pk, on, fan):
    start = int(np.clip(round(on * 24000) - 2400, 0, len(samples) - 2400))
    spec, hz = _stft(samples[start:], 120, 12)
    times = (start + 60 + 12 * np.arange(len(spec))) / 24000

    def band(lo, hi):
        x = spec[:, (hz >= lo) & (hz <= hi)]
        iv = (x[:, :, :1].conj() * x[:, :, 1:]).real.sum(axis=1)
        energy = np.maximum(.5 * np.sum(abs(x)**2, axis=(1, 2)), 1e-12)
        return iv, energy

    core = band(pk - 300, pk + 300)
    upper = band(pk + 400, 8500)
    overtone = band(9000, 11500)

    def attack(e):
        short = np.convolve(e, np.ones(8) / 8, 'same')
        before = np.roll(np.convolve(e, np.ones(20) / 20, 'same'), 14)
        return short / np.maximum(before, np.percentile(short, 10)), short

    # Use the sharp upper partial to time each impact, but not for direction:
    # the highest frequencies have substantial spatial aliasing.
    r1, p1 = attack(core[1])
    r2, p2 = attack(overtone[1])
    score = r2 * np.sqrt(r1) * (p1 * p2)**.15
    score[:35] = score[-40:] = 0

    def direct(pair, k, left=5, right=5):
        i, e = pair
        return i[k-left:k+right].sum(0) / e[k-left:k+right].sum()

    candidates = []
    for _ in range(10):
        k = score.argmax()
        strength = score[k]
        if not strength:
            break
        score[max(0, k-100):k+100] = 0
        coh = np.linalg.norm(direct(core, k))
        near = abs(times[k] - on) < .08 and coh > .8
        merit = np.log10(strength) + 2 * coh + 4 * near
        candidates.append((merit, k))
    if not candidates:
        return _unit(core[0].sum(0))
    k = max(candidates)[1]
    # The ringing fundamental can be dominated by a reflection. Compare it
    # with the short broadband click just above the bell line.
    d = direct(core, k)
    flank = direct(upper, k, 6, 6)
    if np.linalg.norm(d) < .8:
        low = direct(band(1300, pk - 400), k)
        click = direct(upper, k, 5, 3)
        if _unit(low) @ _unit(click) > .9:
            return _unit(click + low)
        return _unit(click)
    if np.linalg.norm(d) < .9:
        i, e = core
        sl = slice(k-5, k+5)
        return _unit(i[sl][np.argmax(np.linalg.norm(i[sl], axis=1) / e[sl])])
    # Reject a flank that points strongly back toward the steady fan.
    if (np.linalg.norm(flank) > .55 and _unit(d) @ _unit(flank) > .87
            and fan @ _unit(flank) < .7):
        return _unit(_unit(d) + _unit(flank))
    if np.linalg.norm(flank) < .35:
        return _unit(direct(core, k, 2, 9))
    return _unit(d)


def rays(samples, pk, on):
    """Return (bell, fan) unit vectors from 24 kHz W,Y,Z,X PCM and bell Hz/s."""
    samples = np.asarray(samples)[:, [0, 3, 1, 2]]
    fan = _fan(samples, pk)
    return _bell(samples, pk, on, fan), fan


def direction(az, el):
    a, e = np.radians([az, el])
    return np.array([np.cos(a)*np.cos(e), np.sin(a)*np.cos(e), np.sin(e)])


def angles(vec):
    x, y, z = vec
    return dict(azimuth_deg=float(np.degrees(np.arctan2(y, x))),
                elevation_deg=float(np.degrees(np.arctan2(z, np.hypot(x, y)))))


def first_over(signal, fraction):
    return int(np.flatnonzero(signal >= fraction*signal.max())[0])


def visual(name, reg, frames):
    med = np.median(frames[::3], axis=0).astype('uint8')
    diff = abs(np.diff(frames.astype('f'), axis=0))
    motion = np.maximum(0, diff-5)
    s = reg['scale_factor']
    strength, c, _ = post(med, s)
    foot = np.maximum(0, diff[:, -16:]-4).mean((1, 2))
    fan = foot.mean() > .04 and strength < 35
    weak = False
    if fan:
        # Tall paired near-vertical rails around the hollow tower. Time
        # the end of the crossing foot's final downward sweep, not the bell.
        lines = cv2.HoughLinesP(cv2.Canny(med, 30, 80), 1, np.pi/180, 30,
                                minLineLength=60, maxLineGap=8)
        rails = [(a+b)/2 for a, y, b, z in lines.reshape(-1, 4)
                 if abs(a-b)<15 and min(y, z)<35 and max(y, z)<120] if lines is not None else []
        if not rails:
            raise ValueError('no tower edges at the crossing')
        u = np.median(rails)
        v = med.shape[0]*.4
        j = foot.argmax()
        end = np.flatnonzero(foot[j:] <= .5*foot.max())
        event = j + (end[0] if len(end) else 0) + 1
    elif strength > 35:
        # Find the dark cap next to the support, above its hanging vane.
        u = round(c+19*s)
        profile = med[:100, u-5:u+5].mean(1)
        v = np.convolve(profile, np.ones(8)/8, 'valid')[:80].argmin()+4
        def band(low, high):
            return motion[:, max(0,v+round(low*s)):v+round(high*s), u-18:u+18].sum((1,2))
        cap = band(-8, 6)
        vane = band(18, 65)
        if cap.max() < 7*cap.mean():
            # When only the paper is moving appreciably, use its fastest
            # sweep and allow a short lag to contact at the top.
            event = vane.argmax()+2
            weak = cap.max() < .025*vane.max()
        else:
            j = first_over(cap, .65)
            # Leading edge of a strong hit, or a short mechanical lag if
            # a large vane swing immediately precedes the cap movement.
            event = j
            if j and cap[j-1] > .25*cap.max():
                event -= 1
            if j and vane[max(0,j-5):j].max() > .7*vane.max():
                event += 2
        # Combine lateral motion of the striker with the static cap. Its
        # attachment is higher than the bottom lip picked by the dark profile.
        left = max(0, u-60)
        activity = motion[:, max(0,v-round(6*s)):v+round(40*s), left:u+60].sum((0,1))
        u = np.average(left+np.arange(len(activity)), weights=activity+1e-6)
        v -= 8*s
    else:
        heat = cv2.GaussianBlur(motion.sum(0), (0,0), 8)
        v, u = np.unravel_index(heat.argmax(), heat.shape)
        activity = motion[:, max(0,v-round(9*s)):v+round(9*s), max(0,u-22):u+22].sum((1,2))
        start = first_over(activity, .5)
        event = start + activity[start:start+3].argmax()
        # The moving clapper, not the top of its mounting arm, sets the ray.
    x = reg['crop_x0']+(u+.5)/s
    y = reg['crop_y0']+(v+.5)/s
    ray = direction(180-.1875*x, 90-.1875*y)
    return SimpleNamespace(name=name, reg=reg, fan=fan, ray=ray, time=event/FPS,
                           post=strength>35, weak=weak)


def acoustic(path):
    samples, peak, onset = audio_data(path)
    bell, fan = rays(samples, peak, onset)
    # Derivative of a compressed line envelope gives sub-annotation timing.
    p = abs(np.fft.rfft(samples[:, 0].reshape(-1,480)*np.hanning(480)))**2
    energy = p[:, abs(np.arange(p.shape[1])*50-peak)<80].sum(1)
    rise = np.maximum(0, np.diff(energy**.35))
    k = max(0, round(onset*50)-4)
    attack = rise[k:k+9]
    strike = (k+attack.argmax()+1)/50
    salience = attack.max()/(rise[k:].max()+1e-8)
    # Low-frequency impact, ranked by both prominence and directionality.
    n = 1536
    frames = np.lib.stride_tricks.sliding_window_view(samples, n, axis=0)[::120]
    spec = np.fft.rfft(frames*np.hanning(n), axis=-1)[:, :, 5:8]
    power = (abs(spec[:,0])**2).sum(1)
    i = power.argmax()
    flux = (spec[i,0].conj()*spec[i,[3,1,2]]).real.sum(1)
    coherence = 2*np.linalg.norm(flux)/((abs(spec[i])**2).sum()+1e-8)
    impact = 10*np.log10((power[i]+1)/(np.median(power)+1))*coherence**2
    # Stationary spectral fine structure tags repeated acoustic setups.
    windows = samples[:,0].reshape(-1,2400)*np.hanning(2400)
    floor = np.log(np.quantile(abs(np.fft.rfft(windows))[:,:400]**2, .25, 0)+.01)
    fingerprint = floor-cv2.GaussianBlur(floor[None], (21,1), 5)[0]
    return SimpleNamespace(name=path.name, peak=peak, onset=onset, strike=strike,
                           foot=(i*120+n/2)/RATE, impact=impact, tone=attack.max(),
                           salience=salience, ring=energy.max()**.35,
                           bell=bell, fan=fan, fingerprint=fingerprint)


def wahba(obs, target, weights):
    u, _, vt = np.linalg.svd(target.T @ (weights[:,None]*obs))
    return u @ np.diag([1., 1., np.linalg.det(u@vt)]) @ vt


def candidates(views, sounds):
    # Enumerate only time-feasible edges; constrain repeated visual
    # positions by acoustic fingerprints and fit a shared rigid rotation.
    target = np.array([v.ray for v in views])
    weights = 1/(target@target.T > .98).sum(1)
    corr = np.corrcoef([a.fingerprint for a in sounds])
    edges = []
    for v in views:
        row = []
        for i, a in enumerate(sounds):
            delay = (a.foot if v.fan else a.strike)-v.time
            if not .18 <= delay <= 1.42:
                continue
            if v.fan:
                cost = -a.impact
            elif v.weak:
                cost = 5*a.salience
            else:
                # Prefer both a clear first attack and strong ringing overall:
                # the largest excursion need not be the initial hit.
                cost = -np.log1p(a.tone) - np.log1p(a.ring)
            row.append((i, cost, float(np.clip(delay,.2,1.4))))
        edges.append(row)
    order = sorted(range(len(edges)), key=lambda i: len(edges[i]))
    chosen = {}
    def walk(level, score):
        if level == len(order):
            ids, delays = zip(*(chosen[j] for j in range(len(views))))
            obs = np.array([sounds[i].fan if v.fan else sounds[i].bell for v,i in zip(views,ids)])
            R = wahba(obs, target, weights)
            loss = (((obs@R.T-target)**2).sum(1)*weights).sum()/np.radians(9)**2
            yield float(score+loss), ids, delays, R
            return
        j = order[level]
        for i, cost, dt in edges[j]:
            penalty = 0
            for k, (h, _) in chosen.items():
                if i == h:
                    break
                if views[j].post and views[k].post:
                    repeated = target[j]@target[k]>.98
                    if repeated != (corr[i,h]>.5):
                        penalty += 4
            else:
                chosen[j] = i, dt
                yield from walk(level+1, score+cost+penalty)
                del chosen[j]
    yield from walk(0, 0.)


def assign(views, sounds):
    # Separate the two resonator families at the widest frequency gap.
    # Test both room assignments, without relying on room or file indices.
    peaks = np.sort([a.peak for a in sounds])
    split = peaks[np.diff(peaks).argmax()]
    pools = [[a for a in sounds if (a.peak>split)==high] for high in (False,True)]
    rooms = sorted({v.reg['room_id'] for v in views})
    solutions = []
    for permutation in (pools, pools[::-1]):
        answer = dict(room_mic_rotation_matrix={}, videos={})
        total = 0.
        for room, pool in zip(rooms, permutation):
            group = [v for v in views if v.reg['room_id']==room]
            if len(group)>len(pool):
                break
            options = sorted(candidates(group, pool), key=lambda q:q[0])
            if not options:
                break
            score, ids, offsets, R = options[0]
            total += score
            answer['room_mic_rotation_matrix'][room] = R.tolist()
            for view, idx, dt in zip(group, ids, offsets):
                a = pool[idx]
                answer['videos'][view.name] = dict(view.reg, audio=a.name, audio_offset_sec=dt,
                    bell_onset_sec=float(a.onset), bell=angles(R@a.bell), fan=angles(R@a.fan))
        else:
            solutions.append((total, answer))
    if not solutions:
        raise ValueError('no feasible audio injection')
    return min(solutions, key=lambda x:x[0])[1]


def solve(assets):
    try:
        views = [visual(*row) for row in read_views(assets)]
        sounds = [acoustic(path) for path in sorted(assets.glob('audio_*.wav'))]
        return assign(views, sounds)
    except ValueError as exc:
        # No hypothesis satisfies the timing/room constraints on damaged inputs.
        print(exc)
        return {}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(solve(args.assets), allow_nan=False, indent=2)+'\n')
PYTHON
