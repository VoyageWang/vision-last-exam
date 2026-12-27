"""Scan every decoded frame and snapshot, not just representative images."""

import json
import struct
import subprocess
import sys
from pathlib import Path

import cv2


def main(assets, model):
    cv2.setNumThreads(1)
    detector = cv2.FaceDetectorYN.create(str(model), "", (384, 384), 0.50)
    fields = json.loads(Path(__file__).with_name("fields.json").read_text())
    names = {"seeds.json"} | {f"clip_{i:02d}.mp4" for i in range(1, 9)}
    names |= {f"snap_{i:02d}.png" for i in range(1, 21)}
    assert {p.name for p in assets.iterdir()} == names
    total = sum(p.stat().st_size for p in assets.iterdir())
    assert total <= 24 * 1024**2
    hits = []

    def scan(image, path, index):
        assert image.shape == (384, 384, 3)
        faces = detector.detect(image)[1]
        if faces is not None:
            hits.append((path.name, index, faces[:, -1].tolist()))

    count = 0
    for p, spec in zip(sorted(assets.glob("*.mp4")), fields):
        info = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-count_frames",
                    "-show_format",
                    "-show_streams",
                    "-of",
                    "json",
                    str(p),
                ]
            )
        )
        (stream,) = info["streams"]
        n = spec["field"][1]
        assert int(stream["nb_read_frames"]) == int(stream["nb_frames"]) == n
        assert stream["codec_name"] == "h264" and stream["pix_fmt"] == "yuv420p"
        assert stream["r_frame_rate"] == "10/1" and float(stream["duration"]) == n / 10
        assert set(info["format"]["tags"]) <= {"major_brand", "minor_version", "compatible_brands"}
        assert set(stream["tags"]) <= {"language", "handler_name", "vendor_id"}
        cap = cv2.VideoCapture(str(p))
        for j in range(n):
            ok, image = cap.read()
            assert ok
            scan(image, p, j)
            count += 1
        assert not cap.read()[0]
        cap.release()
    for p in sorted(assets.glob("*.png")):
        buf = p.read_bytes()
        k = 8
        while k < len(buf):
            assert buf[k + 4 : k + 8] in (b"IHDR", b"IDAT", b"IEND")
            k += 12 + struct.unpack(">I", buf[k : k + 4])[0]
        assert k == len(buf)
        scan(cv2.imread(str(p)), p, 0)
    print("bytes", total, "frames", count, "snapshots", 20, "audio streams", 0, "YuNet 0.50 hits", hits)
    assert not hits


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
