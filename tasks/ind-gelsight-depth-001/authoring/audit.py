"""Audit the release, not the raw Zenodo archive. Pass the 2023mar YuNet ONNX path."""

import hashlib
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

assets = Path(__file__).resolve().parents[1] / "environment/assets"
model = Path(sys.argv[1])
cv2.setNumThreads(1)
detector = cv2.FaceDetectorYN.create(str(model), "", (240, 320), 0.50, 0.3, 5000)
report = {
    "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
    "opencv": cv2.__version__,
    "threshold": 0.50,
    "counts_1x_2x": {},
    "bytes": 0,
    "png_chunks": [],
    "sha256": {},
}
expected = {"calibration.json"} | {
    f"{prefix}_{i:02}.png"
    for prefix, n in [("cal", 12), ("probe", 24)]
    for i in range(1, n + 1)
}
assert {p.name for p in assets.iterdir()} == expected
chunks = set()
for path in sorted(assets.iterdir()):
    raw = path.read_bytes()
    assert not path.is_symlink() and not re.search(
        rb"https?://|www\.|exif\x00|gpslatitude|gpslongitude", raw, re.IGNORECASE
    )
    report["bytes"] += len(raw)
    report["sha256"][path.name] = hashlib.sha256(raw).hexdigest()
    if path.suffix != ".png":
        assert set(json.loads(raw)) == {
            "probe_radius_mm",
            "nominal_px_per_mm",
            "calibration",
            "rank_subset",
        }
        labels = json.loads(raw)["calibration"]
        assert set(labels) == {f"cal_{i:02d}" for i in range(1, 13)}
        assert all(set(row) == {"x_mm", "y_mm"} for row in labels.values())
        continue
    size0 = (240, 320) if path.name.startswith("cal_") else (320, 320)
    with Image.open(path) as im:
        assert im.format == "PNG" and im.mode == "RGB" and im.size == size0
        assert not im.info and not im.getexif()
    with Image.open(path) as im:
        im.verify()
    i = 8
    while i < len(raw):
        kind = raw[i + 4 : i + 8].decode("ascii")
        chunks.add(kind)
        i += 12 + int.from_bytes(raw[i : i + 4], "big")
        if kind == "IEND":
            break
    assert i == len(raw) and kind == "IEND"
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    counts = []
    for scale in [1, 2]:
        size = (size0[0] * scale, size0[1] * scale)
        detector.setInputSize(size)
        _, boxes = detector.detect(
            cv2.resize(image, size, interpolation=cv2.INTER_LINEAR)
        )
        counts.append(0 if boxes is None else len(boxes))
    report["counts_1x_2x"][path.name] = counts
report["png_chunks"] = sorted(chunks)
assert chunks == {"IHDR", "IDAT", "IEND"} and report["bytes"] <= 15 * 1024**2
assert not any(sum(pair) for pair in report["counts_1x_2x"].values())
print(json.dumps(report, indent=2))
