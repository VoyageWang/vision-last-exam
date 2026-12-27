#!/usr/bin/env python3
"""Offline deterministic binary {0, 1} verifier for med-dental-fdi-001."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path

VALID_DIHEDRALS = {
    "id",
    "rot90_ccw",
    "rot180",
    "rot270_ccw",
    "hflip",
    "hflip_rot90_ccw",
    "hflip_rot180",
    "hflip_rot270_ccw",
}
VALID_PATHOLOGIES = {"impacted", "caries", "deep_caries", "periapical_lesion"}
VALID_FDI = {10 * q + t for q in (1, 2, 3, 4) for t in range(1, 9)}


class DuplicateKeyError(ValueError):
    pass


def reject_constant(token: str) -> object:
    raise ValueError(f"non-finite JSON constant: {token!r}")


def load_json_reject_duplicates(text: str) -> object:
    def hook(pairs: list[tuple[str, object]]) -> dict[str, object]:
        out: dict[str, object] = {}
        seen_trimmed: set[str] = set()
        for k, v in pairs:
            if not isinstance(k, str):
                raise DuplicateKeyError("non-string JSON key")
            tk = k.strip()
            if not tk or k in out or tk in seen_trimmed:
                raise DuplicateKeyError(f"duplicate or whitespace-colliding JSON key: {k!r}")
            out[k] = v
            seen_trimmed.add(tk)
        return out

    return json.loads(
        text,
        object_pairs_hook=hook,
        parse_float=Decimal,
        parse_constant=reject_constant,
    )


def write_verdict(reward_path: Path, report_path: Path, reward: int, payload: dict) -> None:
    reward_path.write_text(f"{int(reward)}\n", encoding="utf-8")
    report_path.write_text(json.dumps({"reward": int(reward), **payload}, indent=2) + "\n", encoding="utf-8")


def parse_xy(val: object) -> tuple[Decimal, Decimal] | None:
    if not isinstance(val, list) or len(val) != 2:
        return None
    x, y = val
    if isinstance(x, bool) or isinstance(y, bool):
        return None
    if not isinstance(x, (int, Decimal)) or not isinstance(y, (int, Decimal)):
        return None
    try:
        dx = x if isinstance(x, Decimal) else Decimal(x)
        dy = y if isinstance(y, Decimal) else Decimal(y)
    except Exception:
        return None
    if not (dx.is_finite() and dy.is_finite()):
        return None
    if not (Decimal(0) <= dx < Decimal(2048) and Decimal(0) <= dy < Decimal(1024)):
        return None
    return dx, dy


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--reward", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    gt = json.loads(Path(args.gt).read_text(encoding="utf-8"), parse_float=Decimal)
    gt_patches: dict[str, dict] = gt["patches"]
    tol_px = Decimal(gt["center_tolerance_px"])
    tol_px_sq = tol_px * tol_px
    valid_opgs = {f"opg_{i:02d}" for i in range(1, 11)}
    expected_keys = set(gt_patches.keys())

    reward_p = Path(args.reward)
    report_p = Path(args.report)
    pred_p = Path(args.pred)

    if not pred_p.is_file():
        write_verdict(reward_p, report_p, 0, {"error": "missing /workspace/answer.json"})
        return

    try:
        pred = load_json_reject_duplicates(pred_p.read_text(encoding="utf-8"))
    except Exception as exc:
        write_verdict(reward_p, report_p, 0, {"error": f"invalid JSON: {exc}"})
        return

    if not isinstance(pred, dict) or set(pred.keys()) != {"patches"}:
        write_verdict(reward_p, report_p, 0, {"error": "top-level JSON object must contain exact key 'patches'"})
        return

    p_patches = pred.get("patches")
    if not isinstance(p_patches, dict) or set(p_patches.keys()) != expected_keys:
        write_verdict(
            reward_p,
            report_p,
            0,
            {"error": f"'patches' must contain exact keys {sorted(expected_keys)}"},
        )
        return

    req_fields = {"opg_id", "dihedral_from_opg", "center_xy", "fdi", "pathology"}
    opg_ok = 0
    dih_ok = 0
    loc_ok = 0
    fdi_ok = 0
    path_ok = 0
    all_ok = 0
    details: dict[str, dict] = {}

    for pid in sorted(expected_keys):
        g = gt_patches[pid]
        p = p_patches[pid]
        if not isinstance(p, dict) or set(p.keys()) != req_fields:
            details[pid] = {"ok": False, "error": f"patch entry must have exact keys {sorted(req_fields)}"}
            continue

        p_opg = p["opg_id"]
        p_dih = p["dihedral_from_opg"]
        p_xy = parse_xy(p["center_xy"])
        p_fdi = p["fdi"]
        p_pat = p["pathology"]

        if not isinstance(p_opg, str) or p_opg not in valid_opgs:
            details[pid] = {"ok": False, "error": f"invalid opg_id {p_opg!r}"}
            continue
        if not isinstance(p_dih, str) or p_dih not in VALID_DIHEDRALS:
            details[pid] = {"ok": False, "error": f"invalid dihedral_from_opg {p_dih!r}"}
            continue
        if p_xy is None:
            details[pid] = {"ok": False, "error": "invalid center_xy"}
            continue
        if isinstance(p_fdi, bool) or not isinstance(p_fdi, int) or p_fdi not in VALID_FDI:
            details[pid] = {"ok": False, "error": f"invalid FDI integer {p_fdi!r}"}
            continue
        if not isinstance(p_pat, str) or p_pat not in VALID_PATHOLOGIES:
            details[pid] = {"ok": False, "error": f"invalid pathology {p_pat!r}"}
            continue

        o_match = (p_opg == g["opg_id"])
        d_match = (p_dih == g["dihedral_from_opg"])
        dx_err = p_xy[0] - Decimal(g["center_xy"][0])
        dy_err = p_xy[1] - Decimal(g["center_xy"][1])
        dist_sq = dx_err * dx_err + dy_err * dy_err
        dist = math.hypot(float(dx_err), float(dy_err))
        bx, by, bw, bh = (Decimal(v) for v in g["tooth_bbox_xywh"])
        in_bbox = (bx <= p_xy[0] <= bx + bw) and (by <= p_xy[1] <= by + bh)
        l_match = o_match and (dist_sq <= tol_px_sq) and in_bbox
        f_match = (p_fdi == g["fdi"])
        c_match = (p_pat == g["pathology"])

        opg_ok += int(o_match)
        dih_ok += int(d_match)
        loc_ok += int(l_match)
        fdi_ok += int(f_match)
        path_ok += int(c_match)
        joint = o_match and d_match and l_match and f_match and c_match
        all_ok += int(joint)
        details[pid] = {
            "ok": joint,
            "opg_ok": o_match,
            "dihedral_ok": d_match,
            "center_ok": l_match,
            "center_err_px": dist,
            "in_tooth_bbox": in_bbox,
            "fdi_ok": f_match,
            "pathology_ok": c_match,
        }

    reward = 1 if all_ok == len(expected_keys) else 0
    write_verdict(
        reward_p,
        report_p,
        reward,
        {
            "summary": {
                "total_patches": len(expected_keys),
                "joint_ok": all_ok,
                "opg_id_ok": opg_ok,
                "dihedral_ok": dih_ok,
                "center_xy_ok": loc_ok,
                "fdi_ok": fdi_ok,
                "pathology_ok": path_ok,
            },
            "details": details,
        },
    )


if __name__ == "__main__":
    main()
