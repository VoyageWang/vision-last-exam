"""Offline classical-CV ablation probes against the real verifier.

All features are computed from the delivered anonymous images only
(query_*.jpg and reference/taxon_XX/ref_*.jpg). Each baseline produces a
complete label dictionary; the exact correct/total and binary reward are
recorded. Also runs verifier regression checks on malformed submissions.
"""
from __future__ import annotations

import json
import os
import random
import tempfile
from pathlib import Path

import cv2
import numpy as np

TASK = Path(__file__).resolve().parents[1]
ASSETS = TASK / "environment" / "assets"
QUERIES = ASSETS / "queries"
REFS = ASSETS / "reference"
GT = json.loads((TASK / "tests" / "gt.json").read_text())
LABELS = sorted(set(GT.values()))


def _exec_grader():
    src = (TASK / "tests" / "evaluate.py").read_text()
    src = src.replace("ROOT = Path(os.environ.get('VLE_WORKSPACE_DIR', '/workspace'))",
                      "ROOT = Path(os.environ.get('VLE_WORKSPACE_DIR', '/workspace'))")
    return src


def verify_payload(raw: bytes | None, obj=None):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if raw is not None:
            (root / "answer.json").write_bytes(raw)
        elif obj is not None:
            (root / "answer.json").write_text(json.dumps(obj), encoding="utf-8")
        ns = {"__file__": str(TASK / "tests" / "evaluate.py"), "__name__": "grader"}
        src = _exec_grader()
        src = src.replace("REFERENCE = Path(__file__).with_name('gt.json')",
                          "REFERENCE = Path(%r)" % str(TASK / "tests" / "gt.json"))
        src = src.replace("ROOT = Path(os.environ.get('VLE_WORKSPACE_DIR', '/workspace'))",
                          "ROOT = Path(%r)" % str(root))
        src = src.replace("LOG_DIR = Path(os.environ.get('VLE_LOG_DIR', '/logs/verifier'))",
                          "LOG_DIR = Path(%r)" % str(root))
        exec(compile(src, "evaluate.py", "exec"), ns)
        try:
            return int(ns["grade"](root))
        except Exception:
            return 0


def verify_labels(mapping: dict) -> int:
    return verify_payload(None, {"labels": mapping})


# ---------------------------------------------------------------- features

def load_gray_small(im, size=128):
    return cv2.cvtColor(cv2.resize(im, (size, size)), cv2.COLOR_BGR2GRAY)


def f_filesize(path: Path, im):
    return np.array([path.stat().st_size / 1e5, im.shape[1], im.shape[0],
                     im.shape[1] / im.shape[0]], dtype=np.float64)


def f_global_color(im):
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0], None, [32], [0, 180]).ravel()
    s = cv2.calcHist([hsv], [1], None, [16], [0, 256]).ravel()
    v = cv2.calcHist([hsv], [2], None, [16], [0, 256]).ravel()
    return np.concatenate([h / h.sum(), s / s.sum(), v / v.sum()])


def f_stats(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    fg = g < 205
    vals = g[fg] if fg.sum() > 100 else g.ravel()
    return np.array([vals.mean(), vals.std(), np.percentile(vals, 10),
                     np.percentile(vals, 50), np.percentile(vals, 90),
                     im[:, :, 0].mean(), im[:, :, 1].mean(), im[:, :, 2].mean()])


def f_otsu(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, cent = cv2.connectedComponentsWithStats(mask, 8)
    if n <= 1:
        return np.zeros(12)
    idx = 1 + int(np.argmax(st[1:, 4]))
    a = float(st[idx, 4]); x, y, w, h = st[idx, :4]
    m = (lab == idx).astype(np.uint8)
    hu = cv2.HuMoments(cv2.moments(m)).ravel()
    hu = np.sign(hu) * np.log10(np.abs(hu) + 1e-12)
    return np.array([a / 512 / 512, w / 512, h / 512, w / max(h, 1),
                     n - 1, a / (w * h + 1)] + list(hu[:6]))


def f_hog(im):
    g = load_gray_small(im).astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    ang = (np.arctan2(gy, gx) % np.pi) / np.pi * 9.0
    bins = np.minimum(ang.astype(np.int32), 8)
    cell = 16
    ch = 128 // cell
    hist = np.zeros((ch, ch, 9), np.float32)
    for cy in range(ch):
        for cx in range(ch):
            m = mag[cy * cell:(cy + 1) * cell, cx * cell:(cx + 1) * cell]
            b = bins[cy * cell:(cy + 1) * cell, cx * cell:(cx + 1) * cell]
            for k in range(9):
                hist[cy, cx, k] = m[b == k].sum()
    out = []
    for cy in range(ch - 1):
        for cx in range(ch - 1):
            blk = hist[cy:cy + 2, cx:cx + 2].ravel()
            out.append(blk / (np.linalg.norm(blk) + 1e-6))
    return np.concatenate(out)


def f_lbp(im):
    g = load_gray_small(im).astype(np.int16)
    c = g[1:-1, 1:-1]
    offs = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
    code = np.zeros_like(c, dtype=np.int32)
    for i, (dy, dx) in enumerate(offs):
        code |= ((g[1 + dy:g.shape[0] - 1 + dy, 1 + dx:g.shape[1] - 1 + dx] >= c).astype(np.int32) << i)
    h = np.bincount(code.ravel(), minlength=256).astype(np.float64)
    return h / h.sum()


def knn(fq, ref_feats, names, metric="l2"):
    best, bestd = None, 1e18
    for name in names:
        for fr in ref_feats[name]:
            if metric == "l2":
                d = float(np.linalg.norm(fq - fr))
            else:
                d = 1.0 - float(np.dot(fq, fr) /
                                (np.linalg.norm(fq) * np.linalg.norm(fr) + 1e-9))
            if d < bestd:
                bestd, best = d, name
    return best


def match_count(q, refs, labels, detector):
    gq = cv2.cvtColor(q, cv2.COLOR_BGR2GRAY)
    kq, dq = detector.detectAndCompute(gq, None)
    if dq is None or len(kq) < 5:
        return None
    bf = cv2.BFMatcher(cv2.NORM_HAMMING if detector == orb_global else cv2.NORM_L2)
    best, bestscore = None, -1
    for name in labels:
        for r in refs[name]:
            kr, dr = detector.detectAndCompute(cv2.cvtColor(r, cv2.COLOR_BGR2GRAY), None)
            if dr is None:
                continue
            try:
                matches = bf.knnMatch(dq, dr, k=2)
                good = [m for m, n in matches if m.distance < 0.75 * n.distance]
            except Exception:
                good = []
            if len(good) > bestscore:
                bestscore, best = len(good), name
    return best


def template_best(q, refs, labels):
    qs = cv2.resize(q, (256, 256))
    gq = cv2.cvtColor(qs, cv2.COLOR_BGR2GRAY).astype(np.float32)
    best, bestscore = None, -1.0
    for name in labels:
        for r in refs[name]:
            for sz in (64, 96, 128):
                gt = cv2.cvtColor(cv2.resize(r, (sz, sz)), cv2.COLOR_BGR2GRAY).astype(np.float32)
                s = float(cv2.matchTemplate(gq, gt, cv2.TM_CCOEFF_NORMED).max())
                if s > bestscore:
                    bestscore, best = s, name
    return best


sift_global = None
orb_global = None


def main():
    global sift_global, orb_global
    sift_global = cv2.SIFT_create()
    orb_global = cv2.ORB_create(nfeatures=500)

    qpaths = {k: QUERIES / k for k in GT}
    qimgs = {k: cv2.imread(str(p)) for k, p in qpaths.items()}
    refs = {}
    ref_paths = {}
    for name, info in json.loads((TASK / "authoring" / "manifest.json").read_text())["reference"].items():
        refs.setdefault(info["taxon"], []).append(cv2.imread(str(REFS / name)))
        ref_paths.setdefault(info["taxon"], []).append(REFS / name)

    results = {}

    def record(name, mapping):
        ok = sum(int(mapping.get(k) == GT[k]) for k in GT)
        reward = verify_labels(mapping)
        results[name] = {"correct": ok, "total": len(GT), "reward": reward}
        print(f"{name:28s} {ok:2d}/{len(GT)}  reward={reward}")
        assert reward == 0, name

    # 1. random / majority
    rng = random.Random(20261229)
    record("random_uniform", {k: LABELS[rng.randrange(len(LABELS))] for k in GT})
    counts = {l: sum(1 for v in GT.values() if v == l) for l in LABELS}
    majority = max(counts, key=counts.get)
    record("majority_class", {k: majority for k in GT})

    # 2. dimensions / aspect ratio / file size
    feat_fn = lambda p, im: f_filesize(p, im)
    ref_fe = {l: [feat_fn(rp, im) for rp, im in zip(ref_paths[l], refs[l])] for l in LABELS}
    record("filesize_dims_ar_knn", {
        k: knn(feat_fn(qpaths[k], qimgs[k]), ref_fe, LABELS) for k in GT})

    # 3. global colour / brightness histogram + kNN (cosine)
    for fname, fn, metric in [
        ("global_color_hist_knn", f_global_color, "cos"),
        ("global_stats_knn", f_stats, "l2"),
        ("otsu_blob_knn", f_otsu, "l2"),
        ("hog_knn", f_hog, "l2"),
        ("lbp_knn", f_lbp, "cos"),
    ]:
        rf = {l: [fn(im) for im in refs[l]] for l in LABELS}
        record(fname, {k: knn(fn(qimgs[k]), rf, LABELS, metric) for k in GT})

    # 4. SIFT / ORB match-count nearest reference
    record("sift_match_knn", {
        k: (match_count(qimgs[k], refs, LABELS, sift_global) or majority) for k in GT})
    record("orb_match_knn", {
        k: (match_count(qimgs[k], refs, LABELS, orb_global) or majority) for k in GT})

    # 5. multi-scale cv2.matchTemplate nearest reference
    record("match_template_knn", {
        k: (template_best(qimgs[k], refs, LABELS) or majority) for k in GT})

    # ------------------------------------------------------ verifier regression
    good = {"labels": dict(GT)}
    last_key = sorted(GT)[-1]
    assert verify_labels(dict(GT)) == 1
    bad_cases = 0

    def expect0(raw):
        nonlocal bad_cases
        assert verify_payload(raw) == 0
        bad_cases += 1

    for raw in [b"", b"{", b"null", b"[]", b"[]\n", b"\xff\xfe",
                b"{" + b" " * 70000 + b"}", b'{"labels": {}}',
                b'{"labels": ' + b"[" * 3000 + b"]" * 3000 + b"}"]:
        expect0(raw)
    g = json.loads(json.dumps(good))
    raw = json.dumps(g).encode()
    expect0(raw.replace(b'"labels"', b'"label"'))
    expect0(raw.replace(b'"labels"', b'" labels"'))
    expect0(raw.replace(b'"labels":', b'"labels": null, "labels":', 1))
    expect0(raw + b" trailing")
    # wrong / extra / missing keys and wrong value types
    for mut in [
        lambda x: x["labels"].pop(last_key),
        lambda x: x["labels"].update({"query_99.jpg": "taxon_01"}),
        lambda x: x["labels"].update({" query_01.jpg": x["labels"].pop("query_01.jpg")}),
        lambda x: x["labels"].update({"query_01.jpg": 1}),
        lambda x: x["labels"].update({"query_01.jpg": True}),
        lambda x: x["labels"].update({"query_01.jpg": None}),
        lambda x: x["labels"].update({"query_01.jpg": "TAXON_01"}),
        lambda x: x["labels"].update({"query_01.jpg": "taxon_25"}),
        lambda x: x["labels"].update({"query_01.jpg": "taxon_1"}),
        lambda x: x["labels"].update({"query_01.jpg": "taxon_01 "}),
    ]:
        g2 = json.loads(json.dumps(good))
        mut(g2)
        assert verify_payload(None, g2) == 0
        bad_cases += 1
    # duplicate key at nested level: first value wrong, second right
    first_key = sorted(GT)[0]
    dup = json.dumps(good).replace(
        '"%s": "%s"' % (first_key, GT[first_key]),
        '"%s": "taxon_02", "%s": "%s"' % (first_key, first_key, GT[first_key]), 1)
    expect0(dup.encode())
    # every single wrong label must score 0
    for key in GT:
        g2 = json.loads(json.dumps(good))
        g2["labels"][key] = "taxon_02" if GT[key] != "taxon_02" else "taxon_01"
        assert verify_payload(None, g2) == 0
        bad_cases += 1
    # constants
    expect0(json.dumps(good).replace('"taxon_01"', "NaN", 1).encode())
    # unpaired surrogate string value must not crash
    expect0(json.dumps(good).replace('"%s"' % GT[sorted(GT)[0]], '"\\ud800"', 1).encode())
    print("verifier regression cases passed:", bad_cases)

    (TASK / "authoring" / "ablation_results.json").write_text(
        json.dumps({"baselines": results, "verifier_regression_cases": bad_cases},
                   indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
