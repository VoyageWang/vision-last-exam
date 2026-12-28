"""Independent check against source log tracks and all decoded frames."""

from pathlib import Path
import sys, json, cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import REF, SCENES, DURATION, contact, make, warp


def path(a, lead, times):
    t = contact(a) - lead + times
    assert t.min() >= a[0, 0] and t.max() <= a[-1, 0]
    return np.stack(
        [
            np.array(warp(*[np.interp(t, a[:, 0], f) for f in a[:, i : i + 2].T], j)).T
            for j, i in enumerate([1, 5])
        ],
        axis=1,
    )


def check_video(name, expected):
    cap = cv2.VideoCapture(str(assets / (name + ".mp4")))
    for frame in expected:
        ok, img = cap.read()
        assert ok and np.array_equal(frame, cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    assert not cap.read()[0]
    cap.release()
    return len(expected)


if __name__ == "__main__":
    root, meas, labels, out = map(Path, sys.argv[1:])
    tracks = dict(np.load(meas))
    data = json.loads(labels.read_text())
    assets = Path(__file__).resolve().parents[1] / "environment/assets"
    cues = json.loads((assets / "queries.json").read_text())
    results = {}
    n = 0
    for i, k in enumerate(REF, 1):
        d = data[str(k)]
        duration = 2 * round((d["t_hit_ms"] + 48) / 2)
        n += check_video(
            f"ref_{i:02d}",
            make(root, tracks, [(k, d["contact"] - d["start"])], duration),
        )
    for i, scene in enumerate(SCENES, 1):
        name = f"throw_{i:02d}"
        k, lead = scene[0]
        d = data[str(k)]
        t = np.arange(1, DURATION, 2)
        x, y, z = [path(tracks[str(key)], l, t) for key, l in scene]
        cue_dist = np.linalg.norm(
            np.array([a[2, 0] for a in (x, y, z)]) - cues[name], axis=1
        )
        sep = np.linalg.norm(x - y, axis=2)
        closest = sep.min(1).argmin()
        tm = t[closest]
        fraction = (DURATION - lead) / (d["t_hit_ms"] + d["start"] - d["contact"])
        assert cue_dist[0] < 12 < min(cue_dist[1:]) and 0.30 <= fraction <= 0.48
        assert 10 < tm < 190 and np.all(sep[closest] < 7) and np.all(sep[[0, -1]] > 14)
        assert (tm - lead) * (tm - scene[1][1]) < 0
        results[name] = {
            "cue_distances_px": cue_dist.round(3).tolist(),
            "visible_fraction": round(fraction, 5),
            "near_pass_ms": int(tm),
            "separation_LR_px": sep[closest].round(3).tolist(),
            "target_rising": bool(tm > lead),
        }
        n += check_video(name, make(root, tracks, scene, DURATION))
    report = {"exact_rgb_frames": n, "queries": results}
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
