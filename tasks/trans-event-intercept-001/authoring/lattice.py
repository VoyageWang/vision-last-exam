"""Look for coherent sensor-period residue even with the private inverse warp."""

from pathlib import Path
import sys, json
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import W, H, warp


def isolated(im):
    # An uncrowded Gaussian PSF is the *most* favorable case for recovering
    # individual native addresses. Ignore dim tails and fused/saturated blobs.
    y, x = np.nonzero((im >= 62) & (im <= 94))
    keep = (x >= 4) & (x < W - 4) & (y >= 4) & (y < H - 4)
    x, y = x[keep], y[keep]
    off = np.arange(-4, 5)
    boxes = im[y[:, None, None] + off[None, :, None], x[:, None, None] + off]
    mass = boxes.sum((1, 2))
    ok = (abs(mass.astype(float) - 358) <= 6) & (
        boxes.reshape(len(boxes), 81).argmax(1) == 40
    )
    boxes = boxes[ok]
    mass = mass[ok]
    return np.column_stack(
        (x[ok] + (boxes.sum(1) @ off) / mass, y[ok] + (boxes.sum(2) @ off) / mass)
    )


def inverse(p, c):
    # Solve numerically rather than estimating the rig from videos. This gives
    # the diagnostic more information than the solver is allowed to use.
    x, y = np.full(len(p), 152.0), np.full(len(p), 120.0)
    for _ in range(5):
        u, v = warp(x, y, c)
        du, dv = p[:, 0] - u, p[:, 1] - v
        a, b = (np.array(warp(x + 0.001, y, c)) - [u, v]) * 1000
        g, h = (np.array(warp(x, y + 0.001, c)) - [u, v]) * 1000
        det = a * h - b * g
        x += (h * du - g * dv) / det
        y += (a * dv - b * du) / det
    return np.column_stack((x, y))


def stats(x):
    # Circular histogram FFT, plus lagged phase autocorrelations along the
    # decoded event sequence. A recoverable constant phase would approach 1.
    hist = np.histogram(x % 1, bins=64, range=(0, 1))[0]
    fft = abs(np.fft.rfft(hist)) / len(x)
    a = np.exp(2j * np.pi * x)
    corr = [abs(np.mean(a[lag:] * a[:-lag].conj())) for lag in range(1, 17)]
    return dict(
        n=len(x),
        fundamental=float(fft[1]),
        peak_harmonic_1_8=float(max(fft[1:9])),
        max_acf_1_16=float(max(corr)),
        within_005=float(np.mean(abs(x - np.rint(x)) <= 0.05)),
    )


def audit(assets):
    samples = [[], []]
    for path in sorted(assets.glob("*.mp4")):
        cap = cv2.VideoCapture(str(path))
        while True:
            ok, im = cap.read()
            if not ok:
                break
            for c, panel in enumerate(np.hsplit(im, 2)):
                for p in (0, 2):
                    samples[c].append(isolated(cv2.extractChannel(panel, p)))
        cap.release()
    results = {}
    for c, points in enumerate(samples):
        native = inverse(np.vstack(points), c)
        for axis, x in zip("xy", native.T):
            s = stats(x)
            control = stats(np.rint(x))
            print(c, axis, s)
            results[f"panel_{c}_{axis}"] = s
            assert (
                len(x) > 500
                and s["peak_harmonic_1_8"] < 0.095
                and s["max_acf_1_16"] < 0.095
                and 0.06 < s["within_005"] < 0.14
            )
            assert control["fundamental"] > 0.99 and control["max_acf_1_16"] > 0.99
    return results


if __name__ == "__main__":
    report = audit(Path(__file__).resolve().parents[1] / "environment/assets")
    Path(sys.argv[1]).write_text(json.dumps(report, indent=2) + "\n")
