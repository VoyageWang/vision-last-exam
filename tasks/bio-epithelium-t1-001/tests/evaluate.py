"""Offline, all-or-nothing lineage and contact-graph verifier."""

import json
import os
import stat
import sys
from decimal import Decimal
from pathlib import Path

LIMIT = 262144
SNAPSHOTS = {f"snap_{n:02d}.png" for n in range(1, 21)}
EDGES = ("final_adjacencies", "lost_adjacencies", "gained_adjacencies")


def require(ok):
    if not ok:
        raise ValueError("invalid or incorrect answer")


def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k and k == k.strip() and k not in result)
        result[k] = v
    return result


def reject(_):
    raise ValueError("non-finite number")


def submission(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= LIMIT)
        raw = f.read(LIMIT + 1)
        require(len(raw) == info.st_size)
    return json.loads(
        raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject, parse_float=Decimal
    )


def fields(obj, expected):
    require(type(obj) is dict and obj.keys() == set(expected))


def check_point(point):
    require(type(point) is list and len(point) == 2)
    require(all(type(v) is int and 0 <= v < 384 for v in point))


def hit(point, runs):
    x, y = point
    return any(row == y and left <= x <= right for row, left, right in runs)


def check_cell(item, truth, frames):
    require(type(item) is dict)
    fate = item.get("fate")
    masks = truth["masks"]
    if fate == "survivor":
        fields(item, ["fate", "point"])
        check_point(item["point"])
        return truth["fate"] == fate and hit(item["point"], masks[0])
    if fate == "extruded":
        fields(item, ["fate", "extrusion_frame"])
        t = item["extrusion_frame"]
        require(type(t) is int and 1 <= t < frames)
        return truth["fate"] == fate and abs(t - truth["extrusion_frame"]) <= 3
    if fate == "divided":
        fields(item, ["fate", "division_frame", "daughters"])
        t = item["division_frame"]
        require(type(t) is int and 1 <= t < frames)
        points = item["daughters"]
        require(type(points) is list and len(points) == 2)
        for p in points:
            check_point(p)
        if truth["fate"] != fate or abs(t - truth["division_frame"]) > 2:
            return False
        return any(hit(points[i], masks[0]) and hit(points[1 - i], masks[1]) for i in (0, 1))
    raise ValueError("invalid cell schema")


def parse_edges(pairs, allowed):
    require(type(pairs) is list)
    found = set()
    for pair in pairs:
        require(type(pair) is list and len(pair) == 2)
        require(all(type(k) is str and k in allowed for k in pair))
        a, b = sorted(pair)
        require(a != b and (a, b) not in found)
        found.add((a, b))
    return found


def diagnostics(gt):
    return {
        "reward": 0,
        "snapshots_ok": 0,
        "pose_ok": 0,
        "cells_ok": 0,
        "cells_total": sum(len(c["cells"]) for c in gt.values()),
        "edge_sets_ok": 0,
        "edge_sets_total": len(EDGES) * len(gt),
        "clips_ok": 0,
        "clips": {},
    }


def correct_angle(value, target):
    require(type(value) in (int, Decimal))
    require(0 <= value < 360)
    # Only operate on the fixed, millidegree GT. Compare the submitted
    # decimal verbatim: even subtraction could round a long mantissa.
    tolerance = Decimal("2.5")
    return any(
        center - tolerance <= value <= center + tolerance
        for center in (target, target - 360, target + 360)
    )


def evaluate(answer, gt):
    fields(answer, gt)
    report = diagnostics(gt)
    assigned = set()
    for name, truth in gt.items():
        clip = answer[name]
        fields(clip, ["snapshot", "mirrored", "rotation_deg", "cells", *EDGES])
        snap, mirror = clip["snapshot"], clip["mirrored"]
        require(type(snap) is str and snap in SNAPSHOTS and snap not in assigned)
        assigned.add(snap)
        require(type(mirror) is int and mirror in (0, 1))
        snap_ok = snap == truth["snapshot"]
        angle_ok = correct_angle(clip["rotation_deg"], truth["rotation_deg"])
        pose_ok = angle_ok and mirror == truth["mirrored"]
        cells = clip["cells"]
        fields(cells, truth["cells"])
        c_ok = sum(check_cell(cells[k], cell, truth["frames"]) for k, cell in truth["cells"].items())
        survivors = {k for k, cell in cells.items() if cell["fate"] == "survivor"}
        e_ok = sum(
            parse_edges(clip[key], survivors) == {tuple(sorted(p)) for p in truth[key]} for key in EDGES
        )
        passed = snap_ok and pose_ok and c_ok == len(cells) and e_ok == len(EDGES)
        report["snapshots_ok"] += snap_ok
        report["pose_ok"] += pose_ok
        report["cells_ok"] += c_ok
        report["edge_sets_ok"] += e_ok
        report["clips_ok"] += passed
        report["clips"][name] = {
            "snapshots_ok": int(snap_ok),
            "pose_ok": int(pose_ok),
            "cells_ok": c_ok,
            "cells_total": len(cells),
            "edge_sets_ok": e_ok,
            "clips_ok": int(passed),
        }
    report["reward"] = int(report["clips_ok"] == len(gt))
    return report


if __name__ == "__main__":
    gt = json.loads(Path(__file__).with_name("gt.json").read_text(), parse_float=Decimal)
    try:
        report = evaluate(submission(sys.argv[1]), gt)
    except Exception as exc:  # noqa: BLE001 - malformed submissions must always yield zero
        report = diagnostics(gt)
        report["error"] = str(exc)[:200]
    Path(sys.argv[2]).write_text(json.dumps(report, indent=2) + "\n")
    Path(sys.argv[3]).write_text(f"{report['reward']}\n")
