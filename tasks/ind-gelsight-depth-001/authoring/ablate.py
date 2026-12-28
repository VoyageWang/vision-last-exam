"""Run predicted centers through the production verifier. Never use labels in predictions."""

import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REF = runpy.run_path(str(ROOT / "authoring/reference_solver.py"))
ASSETS = ROOT / "environment/assets"


def raw_registration(im, base):
    # Full-circle normalized cross-correlation of uncorrected RGB backgrounds.
    y, x = np.mgrid[12:308:7, 12:228:7].astype("f")
    ref = base[12:308:7, 12:228:7]
    ref = ref - ref.mean((0, 1))

    def corr(pair):
        a, b = REF["pose"](*pair).astype("f")
        v = cv2.remap(
            im, a[0] * x + a[1] * y + a[2], b[0] * x + b[1] * y + b[2], cv2.INTER_LINEAR
        )
        v -= v.mean((0, 1))
        return (v * ref).sum() / np.linalg.norm(v)

    coarse = max(((i, j) for i in range(360) for j in (0, 1)), key=corr)
    best = max(((coarse[0] + i / 20, coarse[1]) for i in range(-20, 21)), key=corr)
    m = REF["pose"](*best)
    flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    return cv2.warpAffine(im, m, (240, 320), flags=flags), cv2.warpAffine(
        np.ones(im.shape[:2], "f"), m, (240, 320), flags=flags
    ) > 0.999


def predict():
    model, ranked = REF["calibrate"](ASSETS)
    cases = {
        k: {}
        for k in (
            "rgb_centroid",
            "template_only",
            "no_drift_fit",
            "raw_correlation",
            "full",
        )
    }
    for path in sorted(ASSETS.glob("probe_*.png")):
        query = REF["read"](path)
        im, valid = REF["align"](query, model.base)
        raw = cv2.GaussianBlur((im - model.base) * valid[:, :, None], (11, 11), 2)
        corrected = REF["fit_drift"](im, model.base, valid)
        _, template, center = model.locate(corrected, valid)
        naive, mask = raw_registration(query, model.base)
        estimates = {
            "rgb_centroid": REF["centroid"](raw),
            "template_only": template,
            "no_drift_fit": model.locate(raw, valid)[2],
            "raw_correlation": model.locate(
                REF["fit_drift"](naive, model.base, mask), mask
            )[2],
            "full": center,
        }
        for key, value in estimates.items():
            cases[key][path.stem] = model.bench(value)
    return {k: REF["answer"](points, ranked) for k, points in cases.items()}


def main():
    cases = predict()
    gt = json.loads((ROOT / "tests/gt.json").read_text())
    limits = {
        "rgb_centroid": 4,
        "template_only": 16,
        "no_drift_fit": 12,
        "raw_correlation": 24,
    }
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, pred in cases.items():
            (folder / "answer.json").write_text(json.dumps(pred))
            print(name, flush=True)
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(ROOT / "tests/evaluate.py"),
                    "--pred",
                    str(folder / "answer.json"),
                    "--gt",
                    str(ROOT / "tests/gt.json"),
                    "--report",
                    str(folder / "report.json"),
                    "--reward",
                    str(folder / "reward.txt"),
                ],
                check=True,
            )
            result = json.loads((folder / "report.json").read_text())
            assert result["schema_ok"] and result["reward"] == int(name == "full")
            assert int((folder / "reward.txt").read_text()) == result["reward"]
            errors = np.array(
                [
                    [abs(pred["probes"][k][a] - row[a]) for a in ("x_mm", "y_mm")]
                    for k, row in gt["probes"].items()
                ]
            )
            print("max absolute XY errors (mm):", errors.max(0), flush=True)
            if name == "full":
                assert errors.max() <= 0.22 / 2 and result["samples_passed"] == 24
            else:
                assert result["samples_passed"] < limits[name]


if __name__ == "__main__":
    main()
