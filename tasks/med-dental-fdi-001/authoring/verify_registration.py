#!/usr/bin/env python3
"""Verify deterministic 8-way dihedral ZNCC registration of all 24 patches against opg_01..opg_10."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

INV_DIHEDRAL = {
    "id": lambda a: a,
    "rot90_ccw": lambda a: np.rot90(a, k=3),
    "rot180": lambda a: np.rot90(a, k=2),
    "rot270_ccw": lambda a: np.rot90(a, k=1),
    "hflip": lambda a: np.fliplr(a),
    "hflip_rot90_ccw": lambda a: np.fliplr(np.rot90(a, k=3)),
    "hflip_rot180": lambda a: np.fliplr(np.rot90(a, k=2)),
    "hflip_rot270_ccw": lambda a: np.fliplr(np.rot90(a, k=1)),
}


def main() -> None:
    assets = Path(sys.argv[1])
    opgs = {
        f"opg_{i:02d}": np.array(Image.open(assets / f"opg_{i:02d}.png").convert("L"), dtype=np.float32)
        for i in range(1, 11)
    }
    out = {}
    for k in range(1, 25):
        pid = f"patch_{k:02d}"
        pim = np.array(Image.open(assets / f"{pid}.png").convert("L"), dtype=np.uint8)
        best = (-1.0, "", "", 0.0, 0.0)
        for dname, fn in INV_DIHEDRAL.items():
            tpl = np.ascontiguousarray(fn(pim), dtype=np.float32)
            for oid, oim in opgs.items():
                res = cv2.matchTemplate(oim, tpl, cv2.TM_CCOEFF_NORMED)
                _, mx, _, (ix, iy) = cv2.minMaxLoc(res)
                if mx > best[0]:
                    best = (mx, oid, dname, float(ix + 112), float(iy + 112))
        out[pid] = {"zncc": round(best[0], 5), "opg_id": best[1], "dihedral_from_opg": best[2], "center_xy": [best[3], best[4]]}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
