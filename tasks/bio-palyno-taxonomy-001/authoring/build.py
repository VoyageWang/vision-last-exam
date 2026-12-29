"""Build the anonymous PalynoIrati palynomorph taxonomy task (v2).

Reads the expert-labelled source tree (PalynoIrati_dataset/<Taxon>/*.jpg),
applies a deterministic quality filter, near-duplicate clustering, YuNet and
label-box screens, and a seeded split into labelled reference plates and
anonymous query images. All delivered images are flat-field normalised,
specimen-centred 512x512 JPEG (quality 95) images with metadata stripped.

Usage:
    python3 build.py <PalynoIrati_dataset_dir>
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np

TASK = Path(__file__).resolve().parents[1]
ASSETS = TASK / "environment" / "assets"
REF_DIR = ASSETS / "reference"
QUERY_DIR = ASSETS / "queries"

SIZE = 512
MARGIN = 0.86
BG_LEVEL = 240.0

# 20 closely related bisaccate / taeniate / striate / polyplicate / monosaccate
# palynomorph genera (no charcoal, eggs or other coarse classes). Order here is
# only for the build; anonymous labels are assigned by a seeded permutation.
TAXA = [
    "Alisporites",
    "Platysaccus",
    "Protohaploxypinus",
    "Lueckisporites",
    "Limitisporites",
    "Lunatisporites",
    "Striatopodocarpites",
    "Striatoabieites",
    "Vittatina",
    "Pakhapites",
    "Staurosaccites",
    "Ephedripites_Equisetosporites",
    "Scheuringipollenites",
    "Vesicaspora",
    "Caheniasaccites",
    "Cannanoropollis",
    "Potonieisporites",
    "Falcisporites",
    "Cf_Ibisporites",
    "Corisaccites",
]

SEED_TAXON_MAP = 20261230
SEED_SPLIT = 20261231
SEED_QUERY_ORDER = 20261232
N_REF = 3
N_QUERIES = 44
N_THREE = 4  # four taxa get 3 queries, sixteen get 2 => 44 queries total
JPEG_QUALITY = 95

# Objective quality thresholds (applied to the normalised 512x512 image).
MIN_DOM_FRAC = 0.08
MAX_DOM_FRAC = 0.62
MIN_DOMINANCE = 0.65
MAX_ASPECT = 2.4
MIN_LAPLACIAN_VAR = 150.0
MIN_FG_STD = 22.0
MIN_MAXDIM_SRC = 0.45
DEDUP_HP_CORR = 0.50
YUNET_MODEL = Path("/ssd1/wangyuji/VLE/analysis_01/face_model/face_detection_yunet_2023mar.onnx")
YUNET_CONF = 0.50


def normalize(path: str):
    """Flat-field normalise, crop the dominant specimen, centre on 512 canvas."""
    im = cv2.imread(path).astype(np.float32)
    h, w = im.shape[:2]
    k = max(3, int(0.03 * min(h, w)))
    ring = np.concatenate([
        im[:k].reshape(-1, 3), im[-k:].reshape(-1, 3),
        im[:, :k].reshape(-1, 3), im[:, -k:].reshape(-1, 3),
    ])
    bg = np.median(ring, axis=0)
    norm = np.clip(im / np.maximum(bg, 1.0), 0.0, 2.0)
    d = np.sqrt(((norm - 1.0) ** 2).sum(2))
    fg = (d > 0.16).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, cent = cv2.connectedComponentsWithStats(fg, 8)
    if n <= 1:
        bbox = (0, 0, w, h)
    else:
        areas = st[1:, 4]
        mx = areas.max()
        keep = [i + 1 for i, a in enumerate(areas) if a >= 0.12 * mx]
        ys, xs = np.where(np.isin(lab, keep))
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        bbox = (int(x0), int(y0), int(x1 - x0 + 1), int(y1 - y0 + 1))
    x0, y0, bw, bh = bbox
    pad = int(0.02 * max(bw, bh))
    x0 = max(0, x0 - pad); y0 = max(0, y0 - pad)
    x1 = min(w, x0 + bw + 2 * pad); y1 = min(h, y0 + bh + 2 * pad)
    crop = norm[y0:y1, x0:x1]
    ch, cw = crop.shape[:2]
    scale = MARGIN * SIZE / max(ch, cw)
    nh, nw = max(1, int(round(ch * scale))), max(1, int(round(cw * scale)))
    rs = cv2.resize(crop, (nw, nh),
                    interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    canvas = np.ones((SIZE, SIZE, 3), np.float32)
    oy, ox = (SIZE - nh) // 2, (SIZE - nw) // 2
    canvas[oy:oy + nh, ox:ox + nw] = rs
    out = np.clip(canvas * BG_LEVEL, 0, 255).astype(np.uint8)
    # Re-neutralise interior background so background colour is identical
    # across every delivered image (median background -> 240,240,240).
    g = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
    m = np.zeros_like(g, bool)
    m[40:SIZE - 40, 40:SIZE - 40] = True
    sel = (g > 212) & m
    if sel.sum() > 500:
        bg2 = np.median(out[sel].reshape(-1, 3), axis=0)
        out = np.clip(out.astype(np.float32) * (BG_LEVEL / np.maximum(bg2, 1.0)),
                      0, 255).astype(np.uint8)
    return out, dict(src_wh=[w, h], bbox=[int(x0), int(y0), int(x1 - x0), int(y1 - y0)],
                     scale=round(float(scale), 4), bg=[round(float(v), 2) for v in bg])


def quality_metrics(out: np.ndarray, meta: dict):
    g = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
    fg = (g < 205).astype(np.uint8)
    n, lab, st, cent = cv2.connectedComponentsWithStats(fg, 8)
    if n < 2:
        return None
    areas = st[1:, 4]
    idx = 1 + int(areas.argmax())
    x, y, bw, bh = st[idx, :4]
    dom = float(areas.max()) / (SIZE * SIZE)
    domfrac = float(areas.max()) / max(float(areas.sum()), 1.0)
    ar = float(max(bw, bh)) / max(float(min(bw, bh)), 1.0)
    roi = g[max(0, y):y + bh, max(0, x):x + bw].astype(np.float32)
    lap = float(cv2.Laplacian(roi, cv2.CV_32F).var())
    fgstd = float(g[fg > 0].std())
    sw, sh = meta["src_wh"]
    bx, by, bww, bhh = meta["bbox"]
    maxdim = max(bww / sw, bhh / sh)
    ok = (MIN_DOM_FRAC <= dom <= MAX_DOM_FRAC and domfrac >= MIN_DOMINANCE
          and ar <= MAX_ASPECT and lap >= MIN_LAPLACIAN_VAR
          and fgstd >= MIN_FG_STD and maxdim >= MIN_MAXDIM_SRC)
    return dict(ok=bool(ok), dom=round(dom, 3), domfrac=round(domfrac, 2),
                ar=round(ar, 2), lap=round(lap, 1), fgstd=round(fgstd, 1),
                maxdim=round(float(maxdim), 2))


def hp_vec(out: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(cv2.resize(out, (128, 128)), cv2.COLOR_BGR2GRAY).astype(np.float32)
    hp = g - cv2.GaussianBlur(g, (0, 0), 4)
    hp = hp.ravel()
    return (hp - hp.mean()) / (hp.std() + 1e-6)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: build.py <PalynoIrati_dataset_dir>")
    src_root = Path(sys.argv[1]).resolve()

    # 1. Anonymous taxon labels via seeded permutation.
    rng_map = np.random.default_rng(SEED_TAXON_MAP)
    perm = rng_map.permutation(len(TAXA)).tolist()
    anon_of_taxon = {TAXA[i]: f"taxon_{j + 1:02d}" for j, i in enumerate(perm)}
    taxon_of_anon = {v: k for k, v in anon_of_taxon.items()}

    # 2. Load, normalise and score every source image.
    face_det = None
    if YUNET_MODEL.is_file():
        # Screen with a 0.05 safety margin below the 0.50 audit threshold.
        face_det = cv2.FaceDetectorYN.create(str(YUNET_MODEL), "", (320, 320),
                                             YUNET_CONF - 0.05, 0.30, 5000)

    def face_clear(img: np.ndarray) -> bool:
        if face_det is None:
            return True
        ok, buf = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 9])
        assert ok
        dec = cv2.imdecode(np.frombuffer(buf.tobytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
        bgr = cv2.cvtColor(dec, cv2.COLOR_GRAY2BGR)
        for scale in (1, 2):
            x = (cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
                 if scale == 2 else bgr)
            face_det.setInputSize((x.shape[1], x.shape[0]))
            _, faces = face_det.detect(x)
            if faces is not None and len(faces):
                return False
        return True

    def label_box_free(img: np.ndarray) -> bool:
        """Reject micrographs carrying a bright rectangular overlay box with dark text."""
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        bright = (g >= 246).astype(np.uint8)
        n, lab, st, cent = cv2.connectedComponentsWithStats(bright, 8)
        for i in range(1, n):
            x, y, w, h, a = st[i]
            if not (24 <= w <= 180 and 12 <= h <= 70 and a >= 250):
                continue
            if a / (w * h + 1) < 0.5:
                continue
            roi = g[y:y + h, x:x + w]
            dm = (roi < 130).astype(np.uint8)
            if int(dm.sum()) < 25:
                continue
            nd, _, dst, _ = cv2.connectedComponentsWithStats(dm, 8)
            glyphs = sum(1 for j in range(1, nd) if dst[j, 4] >= 8)
            if glyphs >= 3:
                return False
        return True

    records = []  # dict per source image
    for taxon in TAXA:
        files = sorted(glob.glob(str(src_root / taxon / "*.jpg")))
        assert files, f"no images for {taxon}"
        for f in files:
            out, meta = normalize(f)
            q = quality_metrics(out, meta)
            if q and q["ok"] and not face_clear(out):
                q = dict(q)
                q["ok"] = False
                q["yunet_fp"] = True
            if q and q["ok"] and not label_box_free(out):
                q = dict(q)
                q["ok"] = False
                q["label_box"] = True
            records.append(dict(taxon=taxon, path=f, name=os.path.basename(f),
                                out=out, meta=meta, q=q, vec=hp_vec(out)))
    print("scanned", len(records), "source images")

    # 3. Near-duplicate clustering (high-pass correlation >= 0.50).
    V = np.stack([r["vec"] for r in records])
    S = (V @ V.T) / V.shape[1]
    N = len(records)
    parent = list(range(N))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(N):
        for j in range(i + 1, N):
            if S[i, j] >= DEDUP_HP_CORR:
                union(i, j)
    clusters = collections.defaultdict(list)
    for i in range(N):
        clusters[find(i)].append(i)

    # 4. Keep one quality-passing image per cluster (sharpest Laplacian).
    pool = collections.defaultdict(list)
    kept_ids = []
    for c in clusters.values():
        cands = [i for i in c if records[i]["q"] and records[i]["q"]["ok"]]
        if not cands:
            continue
        best = max(cands, key=lambda i: (records[i]["q"]["lap"], records[i]["name"]))
        kept_ids.append(best)
        pool[records[best]["taxon"]].append(best)
    print("dedup pool per taxon:",
          {t: len(pool[t]) for t in TAXA})

    # 5. Seeded split: 3 references and 2-3 queries per taxon.
    rng_split = np.random.default_rng(SEED_SPLIT)
    three_taxa = set(np.random.default_rng(SEED_SPLIT + 1)
                     .permutation(TAXA)[:N_THREE].tolist())
    ref_ids = {}
    query_ids = []  # (taxon, record_id)
    for taxon in TAXA:
        ids = sorted(pool[taxon], key=lambda i: records[i]["name"])
        order = rng_split.permutation(len(ids)).tolist()
        ids = [ids[k] for k in order]
        k_q = 3 if taxon in three_taxa else 2
        assert len(ids) >= N_REF + k_q, (taxon, len(ids))
        ref_ids[taxon] = ids[:N_REF]
        for i in ids[N_REF:N_REF + k_q]:
            query_ids.append((taxon, i))
    assert len(query_ids) == N_QUERIES, len(query_ids)

    # 6. Shuffle query order; assign query_NN names.
    rng_q = np.random.default_rng(SEED_QUERY_ORDER)
    qorder = rng_q.permutation(len(query_ids)).tolist()
    query_ids = [query_ids[k] for k in qorder]

    # 7. Write JPEGs (quality 95, metadata-free).
    import shutil
    for d in (REF_DIR, QUERY_DIR):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    manifest = dict(
        seeds=dict(taxon_map=SEED_TAXON_MAP, split=SEED_SPLIT,
                   three_taxa_seed=SEED_SPLIT + 1, query_order=SEED_QUERY_ORDER),
        thresholds=dict(min_dom_frac=MIN_DOM_FRAC, max_dom_frac=MAX_DOM_FRAC,
                        min_dominance=MIN_DOMINANCE, max_aspect=MAX_ASPECT,
                        min_laplacian_var=MIN_LAPLACIAN_VAR, min_fg_std=MIN_FG_STD,
                        min_maxdim_src=MIN_MAXDIM_SRC, dedup_hp_corr=DEDUP_HP_CORR,
                        size=SIZE, margin=MARGIN, bg_level=BG_LEVEL),
        taxon_map={anon_of_taxon[t]: t for t in TAXA},
        reference={}, queries={}, counts={},
    )

    jpeg_params = [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
    if hasattr(cv2, "IMWRITE_JPEG_SAMPLING_FACTOR"):
        jpeg_params += [cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
                        cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]

    def save_jpg(out: np.ndarray, path: Path):
        ok, buf = cv2.imencode(".jpg", out, jpeg_params)
        assert ok
        path.write_bytes(buf.tobytes())
        return sha256_bytes(buf.tobytes()), len(buf)

    for taxon in TAXA:
        anon = anon_of_taxon[taxon]
        tdir = REF_DIR / anon
        tdir.mkdir(parents=True, exist_ok=True)
        ids = list(ref_ids[taxon])
        order = np.random.default_rng(SEED_SPLIT + 2 + TAXA.index(taxon)).permutation(len(ids)).tolist()
        ids = [ids[k] for k in order]
        for slot, i in enumerate(ids):
            rec = records[i]
            name = f"{anon}/ref_{slot + 1:02d}.jpg"
            h, nbytes = save_jpg(rec["out"], tdir / f"ref_{slot + 1:02d}.jpg")
            manifest["reference"][name] = dict(
                taxon=anon, source=rec["name"], source_taxon=taxon,
                sha256=h, bytes=nbytes, quality=rec["q"], meta=rec["meta"])

    for qi, (taxon, i) in enumerate(query_ids, 1):
        rec = records[i]
        anon = anon_of_taxon[taxon]
        name = f"query_{qi:02d}.jpg"
        h, nbytes = save_jpg(rec["out"], QUERY_DIR / name)
        manifest["queries"][name] = dict(
            taxon=anon, source=rec["name"], source_taxon=taxon,
            sha256=h, bytes=nbytes, quality=rec["q"], meta=rec["meta"])

    manifest["counts"] = {
        "reference": len(manifest["reference"]),
        "queries": len(manifest["queries"]),
        "per_taxon_queries": dict(collections.Counter(
            v["taxon"] for v in manifest["queries"].values())),
    }
    (TASK / "authoring" / "manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8")

    gt = {name: info["taxon"] for name, info in manifest["queries"].items()}
    (TASK / "tests" / "gt.json").write_text(
        json.dumps(gt, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    total = sum(p.stat().st_size for p in ASSETS.rglob("*") if p.is_file())
    print("reference", manifest["counts"]["reference"],
          "queries", manifest["counts"]["queries"],
          "per-taxon", manifest["counts"]["per_taxon_queries"])
    print("total asset bytes", total, round(total / 1024 / 1024, 2), "MiB")


if __name__ == "__main__":
    main()
