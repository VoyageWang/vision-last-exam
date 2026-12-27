"""Camera model for EpiCure Ecad.tif. No labels enter the image path."""

import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import tifffile

SIZE = (384, 384)
MID = 191.5
Y, X = np.indices(SIZE, dtype=np.float32) - MID


def camera(spec, j, shot=None):
    _start, n, _gap, x, y, dx, dy, rate = spec["field"]
    u = min(1.0, j / (n - 1))
    normal = np.array([-dy, dx]) / np.hypot(dx, dy)
    center = np.array([x, y]) + (u - 0.5) * np.array([dx, dy]) + 15 * np.sin(2 * np.pi * u) * normal
    a = cv2.getRotationMatrix2D(center, rate * (u - 0.5) * (n - 1), 1.0)
    a[:, 2] += MID - center
    if j >= n:
        a[:, 2] += spec["drift"][j - n + 1]
    if shot:
        b = cv2.getRotationMatrix2D((MID, MID), shot["rotation_deg"], shot["scale"])
        if shot["mirrored"]:
            b = b @ np.array([[-1.0, 0.0, 383.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
        a = b @ np.vstack([a, [0.0, 0.0, 1.0]])
    corners = np.array([[0, 0, 1], [383, 0, 1], [0, 383, 1], [383, 383, 1]])
    pts = corners @ cv2.invertAffineTransform(a).T
    assert pts.min() >= 1 and pts.max() < 2034
    return a


def capture(movie, spec, j, rng, phase, shot=None):
    start, n = spec["field"][:2]
    u = j / (n - 1)
    frame = movie[start + j].astype("=u2", copy=False)
    image = cv2.warpAffine(frame, camera(spec, j, shot), SIZE).astype("f")
    angle = phase + 1.8 * u
    r2 = (X - 105 * np.cos(angle)) ** 2 + (Y - 115 * np.sin(angle)) ** 2
    patch = 0.82 * np.exp(-r2 / (2 * 73**2))
    image = (1 - patch) * cv2.GaussianBlur(image, (0, 0), 0.90) + patch * cv2.GaussianBlur(
        image, (0, 0), 2.25
    )
    projection = (X * np.cos(angle * 0.7) + Y * np.sin(angle * 0.7)) / 245
    gain = (1 + 0.27 * projection) * (1 - 0.29 * (X**2 + Y**2) / 74000)
    exposure = rng.uniform(0.065, 0.09) if shot else 0.026 * np.exp(-0.64 * u)
    photons = rng.poisson(exposure * gain * image)
    signal = photons + rng.normal(0, 1.55, SIZE)
    return np.clip(np.rint(25 + signal * (4.8 if shot else 13.0)), 0, 255).astype("uint8")


def render(movie, spec, path):
    rng = np.random.default_rng(spec["noise"])
    phase = rng.uniform(0, 2 * np.pi)
    images = [capture(movie, spec, j, rng, phase) for j in range(spec["field"][1])]
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-s",
        "384x384",
        "-r",
        "10",
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "fast",
        "-bf",
        "0",
        "-crf",
        "25",
        "-pix_fmt",
        "yuv420p",
        "-fflags",
        "+bitexact",
        "-flags:v",
        "+bitexact",
        "-f",
        "h264",
        "pipe:1",
    ]
    encoded = subprocess.run(
        command, input=np.stack(images).tobytes(), stdout=subprocess.PIPE, check=True
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-r",
            "10",
            "-f",
            "h264",
            "-i",
            "pipe:0",
            "-c:v",
            "copy",
            "-map_metadata",
            "-1",
            "-map_metadata:s:v",
            "-1",
            "-fflags",
            "+bitexact",
            "-movflags",
            "+faststart",
            "-y",
            str(path),
        ],
        input=encoded.stdout,
        check=True,
    )


def snapshot(movie, spec, shot, path):
    rng = np.random.default_rng(shot["noise"])
    j = spec["field"][1] - 1 + shot["delay"]
    image = capture(movie, spec, j, rng, rng.uniform(0, 2 * np.pi), shot)
    assert cv2.imwrite(str(path), image)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    movie = tifffile.memmap(sys.argv[1], mode="r")
    fields = json.loads(Path(__file__).with_name("fields.json").read_text())
    dest = Path(sys.argv[2])
    dest.mkdir(exist_ok=True)
    for i, spec in enumerate(fields, 1):
        render(movie, spec, dest / f"clip_{i:02d}.mp4")
        for shot in spec["shots"]:
            snapshot(movie, spec, shot, dest / shot["file"])
