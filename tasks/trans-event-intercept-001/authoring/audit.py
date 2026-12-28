"""Audit every decoded frame (including both panels) and the complete asset inventory."""

from pathlib import Path
import hashlib
import json
import subprocess
import sys
import cv2
import numpy as np

assets = Path(__file__).resolve().parents[1] / "environment/assets"
model = Path(sys.argv[1])
cv2.setNumThreads(2)
detector = cv2.FaceDetectorYN.create(str(model), "", (768, 288), 0.50, 0.3, 5000)
files = sorted(assets.glob("*.mp4"))
assert len(files) == 22 and set(assets.iterdir()) == set(files) | {
    assets / "calibration.json",
    assets / "queries.json",
}
size = sum(p.stat().st_size for p in assets.iterdir())
assert size <= 15 * 1024**2
results = {
    "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
    "threshold": 0.5,
    "asset_bytes": size,
    "clips": {},
}
samples = []
for p in files:
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(p),
            ]
        )
    )
    (stream,) = info["streams"]
    assert stream["codec_type"] == "video" and stream["avg_frame_rate"] == "50/1"
    assert not (stream.get("side_data_list") or info["format"].get("side_data_list"))
    assert set(info["format"]["tags"]) <= {
        "minor_version",
        "major_brand",
        "compatible_brands",
    }
    assert stream["tags"] == {
        "language": "und",
        "handler_name": "VideoHandler",
        "vendor_id": "[0][0][0][0]",
        "encoder": "Lavc libx264rgb",
    }
    raw = p.read_bytes()
    assert all(
        s not in raw.lower()
        for s in (b"http:", b"https:", b"www.", b"exif", b"zenodo", b"7868215")
    )
    # Check location markers in container boxes, not random three-byte
    # coincidences inside compressed video packets.
    pos = 0
    while pos < len(raw):
        length = int.from_bytes(raw[pos : pos + 4], "big")
        assert 8 <= length <= len(raw) - pos
        if raw[pos + 4 : pos + 8] != b"mdat":
            box = raw[pos : pos + length].lower()
            assert not any(
                key in box for key in (b"gps", b"location", b"\xa9xyz", b"loci", b"xmp")
            )
        pos += length
    cap = cv2.VideoCapture(str(p))
    n = 0
    counts = [0, 0]
    stills = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        assert (
            im.shape == (288, 768, 3)
            and not im[:, :, 1].any()
            and np.any((im > 0) & (im < 255))
        )
        for j, s in enumerate((1, 2)):
            detector.setInputSize((768 * s, 288 * s))
            _, faces = detector.detect(
                im if s == 1 else cv2.resize(im, None, fx=s, fy=s)
            )
            if faces is not None:
                counts[j] += len(faces)
        if n in (5, 28, 95):
            stills.append(im)
        n += 1
    cap.release()
    assert n == int(stream["nb_frames"]) and (
        n == 102 if p.stem.startswith("throw") else n > 108
    )
    samples.append(
        cv2.resize(
            np.hstack(stills), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA
        )
    )
    results["clips"][p.name] = {
        "frames": n,
        "faces_1x_2x": counts,
        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
    }
    print(p.name, n, counts, flush=True)
    assert counts == [0, 0]
results["frames"] = sum(v["frames"] for v in results["clips"].values())
print("Total frames per scale:", results["frames"], "Bytes:", size)
Path(sys.argv[2]).write_text(json.dumps(results, indent=2) + "\n")
if len(sys.argv) > 3:
    cv2.imwrite(sys.argv[3], np.vstack(samples))
