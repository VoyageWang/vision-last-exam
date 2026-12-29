#!/usr/bin/env python3
"""Private audit of delivered media, metadata, provenance and face screening (v2 JPEG)."""
import hashlib
import json
import struct
from pathlib import Path

import cv2 as cv
import numpy as np

TASK = Path(__file__).resolve().parents[1]
ASSETS = TASK / "environment" / "assets"
YUNET = Path("/ssd1/wangyuji/VLE/analysis_01/face_model/face_detection_yunet_2023mar.onnx")


def jpeg_markers(path):
    """Return the ordered list of JPEG marker codes (without fill bytes)."""
    raw = path.read_bytes()
    if raw[:2] != b"\xff\xd8":
        raise ValueError(f"not JPEG: {path}")
    marks = ["SOI"]
    pos = 2
    while pos + 1 < len(raw):
        if raw[pos] != 0xFF:
            break
        while pos < len(raw) and raw[pos] == 0xFF:
            pos += 1
        if pos >= len(raw):
            break
        m = raw[pos]
        pos += 1
        if m == 0xD9:
            marks.append("EOI")
            break
        if m == 0xDA:
            marks.append("SOS")
            break
        if 0xD0 <= m <= 0xD7 or m == 0x01:
            marks.append(f"RST{m-0xD0}")
            continue
        if pos + 2 > len(raw):
            break
        seglen = struct.unpack(">H", raw[pos:pos + 2])[0]
        name = {0xE0: "APP0", 0xE1: "APP1", 0xE2: "APP2",
                0xED: "APP13", 0xFE: "COM", 0xDB: "DQT",
                0xC0: "SOF0", 0xC2: "SOF2", 0xC4: "DHT"}.get(m, f"0x{m:02X}")
        marks.append(name)
        pos += seglen
    return marks


def main():
    files = sorted(ASSETS.rglob("*.jpg"))
    non_jpg = [p.relative_to(ASSETS).as_posix() for p in ASSETS.rglob("*")
               if p.is_file() and p.suffix != ".jpg"]
    total = sum(p.stat().st_size for p in files)
    hashes = {}
    meta = {}
    bad_chunks = []
    shapes = set()
    allowed_markers = {"SOI", "APP0", "DQT", "SOF0", "DHT", "SOS", "EOI"}
    for p in files:
        rel = p.relative_to(ASSETS).as_posix()
        hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        marks = jpeg_markers(p)
        extra = sorted(set(marks) - allowed_markers)
        if extra:
            bad_chunks.append({"file": rel, "extra_markers": extra})
        im = cv.imread(str(p), cv.IMREAD_UNCHANGED)
        if im is None:
            raise ValueError(f"cannot read {rel}")
        shapes.add(tuple(im.shape))
        meta[rel] = {"shape": list(im.shape), "min": int(im.min()), "max": int(im.max()),
                     "bytes": p.stat().st_size, "markers": marks}
    forbidden = [rel for rel in hashes if any(tok in rel.lower() for tok in
                 ("gt", "answer", "solution", "ground_truth", "alisporites",
                  "platysaccus", "protohaplo", "lueckisporites", "limitisporites",
                  "vittatina", "pakhapites", "staurosaccites", "ephedripites",
                  "lunatisporites", "striatopodo", "striatoabieites", "scheuring",
                  "vesicaspora", "caheniasaccites", "cannanoropollis", "potonieisporites",
                  "falcisporites", "ibisporites", "corisaccites"))]
    dup_hashes = sorted({h for h in hashes.values() if list(hashes.values()).count(h) > 1})

    manifest = json.loads((TASK / "authoring" / "manifest.json").read_text())
    gt = json.loads((TASK / "tests" / "gt.json").read_text())
    assert set(gt) == set(f"query_{i:02d}.jpg" for i in range(1, 45))
    assert set(gt.values()) <= {f"taxon_{i:02d}" for i in range(1, 21)}
    for name, label in gt.items():
        assert manifest["queries"][name]["taxon"] == label
    assert len(gt) == 44
    srcs = [v["source"] for v in manifest["reference"].values()] + \
           [v["source"] for v in manifest["queries"].values()]
    assert len(srcs) == len(set(srcs)), "duplicate source image"
    for name, info in manifest["reference"].items():
        assert hashes[f"reference/{name}"] == info["sha256"]
    for name, info in manifest["queries"].items():
        assert hashes[f"queries/{name}"] == info["sha256"]

    det = cv.FaceDetectorYN.create(str(YUNET), "", (320, 320), 0.50, 0.30, 5000)
    face_hits = []
    for p in files:
        im = cv.imread(str(p), cv.IMREAD_GRAYSCALE)
        bgr = cv.cvtColor(im, cv.COLOR_GRAY2BGR)
        for scale in (1, 2):
            x = cv.resize(bgr, None, fx=scale, fy=scale, interpolation=cv.INTER_CUBIC) if scale == 2 else bgr
            det.setInputSize((x.shape[1], x.shape[0]))
            _, faces = det.detect(x)
            if faces is not None and len(faces):
                face_hits.append({"file": p.relative_to(ASSETS).as_posix(), "scale": scale,
                                  "count": int(len(faces)),
                                  "scores": [float(row[-1]) for row in faces]})

    result = {
        "asset_files": len(files),
        "asset_bytes": total,
        "asset_limit_bytes": 28 * 1024 * 1024,
        "asset_bytes_under_limit": total <= 28 * 1024 * 1024,
        "asset_mib": round(total / 1024 / 1024, 2),
        "all_shapes": sorted(str(s) for s in shapes),
        "non_jpg_files": non_jpg,
        "forbidden_filename_hits": forbidden,
        "duplicate_image_hashes": dup_hashes,
        "bad_jpeg_markers": bad_chunks,
        "image_metadata_sample": {k: meta[k] for k in list(meta)[:3]},
        "query_count": len(gt),
        "reference_count": len(manifest["reference"]),
        "gt_labels_complete": True,
        "yunet_confidence": 0.50,
        "yunet_views": 2 * len(files),
        "yunet_face_hits": face_hits,
    }
    (TASK / "authoring" / "checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in (
        "asset_files", "asset_bytes", "asset_mib", "asset_bytes_under_limit",
        "all_shapes", "non_jpg_files", "forbidden_filename_hits", "duplicate_image_hashes",
        "bad_jpeg_markers", "query_count", "reference_count", "gt_labels_complete",
        "yunet_views", "yunet_face_hits")}, indent=2))


if __name__ == "__main__":
    main()
