"""Rebuild v3 seeds and answers from checksum-pinned EpiCure annotations only."""

import hashlib
import io
import itertools
import json
import pickletools
import runpy
import sys
import zipfile
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import tifffile


def archive(path, expected):
    checksum = hashlib.md5()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            checksum.update(block)
    assert checksum.hexdigest() == expected
    return zipfile.ZipFile(path)


def metadata(raw):
    # Inspect literal records only; never deserialize the supplied pickle.
    ops = list(pickletools.genops(raw))
    data = [v for op, v, _ in ops if op.name == "BINBYTES"]
    points = np.frombuffer(data[0], "<i8").reshape(-1, 3)
    ids = np.frombuffer(data[1], "<u2")
    labels = np.frombuffer(data[2], "<u4")

    def events(start, end):
        keys = {v for op, v, pos in ops if start <= pos < end and op.name.startswith("BININT")}
        return {(int(t), int(k)) for (t, _, _), i, k in zip(points, ids, labels) if i in keys}

    parents = {}
    for j, (op, child, pos) in enumerate(ops):
        if 9454 < pos < 112196 and op.name.startswith("BININT"):
            seq = [o.name for o, _, _ in ops[j + 1 : j + 5]]
            if (
                seq[:2] == ["EMPTY_LIST", "MEMOIZE"]
                and seq[2].startswith("BININT")
                and seq[3] == "APPEND"
            ):
                parents[child] = ops[j + 3][1]
    return events(193094, 197502), events(197534, 200665), parents


def mask_runs(mask):
    runs = []
    for y, row in enumerate(mask):
        for x, end in np.flatnonzero(np.diff(np.r_[False, row, False])).reshape(-1, 2):
            runs.append([y, int(x), int(end) - 1])
    return runs


def graph(m, survivors):
    r, minimum = 1, 8
    y, x = np.where(m[r:-r, r:-r] == 0)
    neighbors = np.stack([m[y + i, x + j] for i in range(2 * r + 1) for j in range(2 * r + 1)])
    edges = set()
    kernel = (np.sum((np.indices((11, 11)) - 5) ** 2, axis=0) < 36).astype("uint8")
    for a, k in survivors.items():
        near = set(np.unique(m[cv2.dilate((m == k).astype("uint8"), kernel) != 0]))
        for b, l in survivors.items():
            if b <= a or l not in near:
                continue
            one, two = neighbors == k, neighbors == l
            shared = one.any(0) & two.any(0) & (one | two | (neighbors == 0)).all(0)
            assert shared.sum() >= minimum, (a, b, shared.sum())
            edges.add((a, b))
    return edges


def extract(frames, spec, divisions, extrusions, parents, last):
    start, n, gap, *_ = spec["field"]
    assert 8 <= gap <= 14
    assert len(frames) == n + gap and len(set(spec["seeds"])) == len(spec["seeds"]) == 25
    present = [set(np.unique(m).tolist()) for m in frames]
    border = set(
        np.unique(
            np.concatenate(
                [
                    frames[:, :2].ravel(),
                    frames[:, -2:].ravel(),
                    frames[:, :, :2].ravel(),
                    frames[:, :, -2:].ravel(),
                ]
            )
        )
    )
    terminal = frames[-1]
    (shot,) = [shot for shot in spec["shots"] if shot["delay"] == gap]
    seeds, survivors, cells = {}, {}, {}
    for i, k in enumerate(spec["seeds"], 1):
        name = f"C{i:02d}"
        dist = cv2.distanceTransform((frames[0] == k).astype("uint8"), cv2.DIST_L2, 5)
        assert dist.max() >= 5 and k not in border
        seeds[name] = list(cv2.minMaxLoc(dist)[3])
        t = next((j for j, keys in enumerate(present) if k not in keys), None)
        if t is None:
            tips = [k]
            survivors[name] = k
            cell = {"fate": "survivor"}
        else:
            assert 3 <= t <= n - 4 and all(k not in keys for keys in present[t:])
            assert last[k] == start + t - 1
            if (start + t, k) in divisions:
                born = set.intersection(*present[t:]) - set.union(*present[:t])
                tips = sorted(l for l in born if parents.get(l) == k)
                assert len(tips) == 2 and not border.intersection(tips)
                for l in tips:
                    assert ((frames[t - 1] == k) & (frames[t] == l)).sum() > 30
                cell = {"fate": "divided", "division_frame": t}
            else:
                assert (start + t - 1, k) in extrusions and t >= 5
                z = np.argwhere(frames[t - 1] == k)
                assert z.min() >= 20 and z.max() < 364
                areas = [(m == k).sum() for m in frames[t - 4 : t]]
                assert areas[0] >= 45 and areas[-1] <= 150 and areas[-1] < areas[0]
                tips = []
                cell = {"fate": "extruded", "extrusion_frame": t}
        cell["masks"] = [mask_runs(terminal == l) for l in tips]
        cells[name] = cell
    first, final = [graph(m, survivors) for m in (frames[0], terminal)]
    lost, gained = first - final, final - first
    flips = sum(
        all(tuple(sorted(pair)) in first & final for pair in itertools.product(p, q))
        for p in lost
        for q in gained
    )
    print(
        "notum",
        start,
        Counter(c["fate"] for c in cells.values()),
        "final/lost/gained",
        len(final),
        len(lost),
        len(gained),
        "T1 motifs",
        flips,
    )
    return seeds, {
        "frames": n,
        "snapshot": shot["file"],
        "mirrored": shot["mirrored"],
        "rotation_deg": shot["rotation_deg"],
        "cells": cells,
        "final_adjacencies": sorted(final),
        "lost_adjacencies": sorted(lost),
        "gained_adjacencies": sorted(gained),
    }


def main(notum, dest):
    cv2.setNumThreads(1)
    camera = runpy.run_path(str(Path(__file__).with_name("render.py")))["camera"]
    fields = json.loads(Path(__file__).with_name("fields.json").read_text())
    assert len(fields) == 8
    shots = [s for spec in fields for s in spec["shots"]]
    assert len(shots) == 20 and {s["file"] for s in shots} == {f"snap_{j:02d}.png" for j in range(1, 21)}
    with archive(notum, "f3b6496cecec2152f341c4c76ac26a2c") as z:
        meta = metadata(z.read("notumMovie/epics/Ecad_epidata.pkl"))
        labels = z.read("notumMovie/epics/Ecad_labels.tif")
    requests = {}
    stacks = [[] for _ in fields]
    for i, spec in enumerate(fields):
        start, n, gap = spec["field"][:3]
        (target,) = [s for s in spec["shots"] if s["delay"] == gap]
        for shot in spec["shots"]:
            assert 0.90 <= shot["scale"] <= 1.10 and 0 <= shot["rotation_deg"] < 360
            assert shot["mirrored"] in (0, 1) and 1 <= shot["delay"] <= 178 - start - n
            if shot != target:
                assert 6 <= abs(shot["delay"] - gap) <= 10 and not 8 <= shot["delay"] <= 14
        for j in range(n + gap):
            shot = target if j == n + gap - 1 else None
            requests.setdefault(start + j, []).append((i, camera(spec, j, shot)))
    last = {}
    with tifffile.TiffFile(io.BytesIO(labels)) as stack:
        for t, page in enumerate(stack.pages):
            m = page.asarray()
            last.update(dict.fromkeys(np.unique(m).tolist(), t))
            for i, affine in requests.get(t, []):
                crop = cv2.warpAffine(m.astype("f"), affine, (384, 384), flags=cv2.INTER_NEAREST)
                stacks[i].append(crop.astype("i"))
    seeds, gt = {}, {}
    for n, (spec, frames) in enumerate(zip(fields, stacks), 1):
        clip = f"clip_{n:02d}"
        seeds[clip], gt[clip] = extract(np.stack(frames), spec, *meta, last)
    dest.mkdir()
    for key, obj in [("seeds", seeds), ("gt", gt)]:
        (dest / (key + ".json")).write_text(json.dumps(obj, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
