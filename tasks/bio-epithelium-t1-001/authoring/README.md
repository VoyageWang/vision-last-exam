# Authoring and verification — 0.3.0

D03, II. Hyper-Capacity. These are **200 local seed observations** from eight windows of one notum recording (191 distinct source tracks), not independent biological replicates. Real EpiCure imagery and curated instance tracks: Zenodo [10.5281/zenodo.20607705](https://doi.org/10.5281/zenodo.20607705), CC BY 4.0; see NOTICE. The microscope degradations are simulated, not a claim about the original recording conditions.

## Reconstruction

Run from a trusted working directory. Use the original `notumMovie.zip` and its unmodified `notumMovie/Ecad.tif`. The authoring environment used NumPy 2.2.6, OpenCV 5.1.0, tifffile 2025.5.10, imagecodecs and FFmpeg 6.1.1 with libx264. Here `T` is the task root, `OUT` is a new directory path, `ZIP` and `TIF` point to the source files, and `YUNET` is the 2023mar detector.

```sh
python -I "$T/authoring/extract.py" "$ZIP" "$OUT"
python -I "$T/authoring/render.py" "$TIF" "$OUT/assets"
cp "$OUT/seeds.json" "$OUT/assets/"
cmp "$OUT/gt.json" "$T/tests/gt.json"
diff -qr "$OUT/assets" "$T/environment/assets"
python -I "$T/authoring/audit_media.py" "$OUT/assets" "$YUNET"
```

`fields.json` is author-only. Each `field` is `[first source index, visible count, gap, center x, center y, net drift x, net drift y, degrees per frame]`. `drift` records translation from the last movie axes for each subsequent offset, estimated by accumulating the negative spatial median of adjacent-frame image flow. `shots` records native delays, independent exposures' RNG seeds, mirror bits, angles, scales and shuffled names. Only one delay per field lies in [8,14]. Each of the 12 foils is 7–10 steps before or after the target in the same moving field. There is no temporal interpolation. The seed list is in local ID order.

`render.py` never reads masks. A single affine map samples each crop from real pixels, including the corners of rotated stills. A moving soft patch mixes Gaussian PSFs (σ 0.90 and 2.25 px). A rotating illumination gradient and radial falloff modulate a bleaching curve, with an end/start exposure ratio of exp(−0.64). Poisson photon counts plus Gaussian read noise are mapped to monochrome intensities. Stills have their own gain, focus phase, exposure and noise realizations. No overlays or cell-specific signal edits. The release has 17,476,227 asset bytes. FFprobe checks a single H.264 stream per clip. YuNet at 0.50 found no faces across all 299 frames and 20 PNGs. File timestamps were normalized before packaging.

`extract.py` checks the source archive MD5, reads `epics/Ecad_labels.tif` and inspects literal event and lineage records in `Ecad_epidata.pkl` with pickletools, without unpickling. The same camera maps sample integer masks by nearest neighbor. All seed tracks stay off the two-pixel border. Seeds are frame-zero distance-transform maxima. Division requires an explicit event, two new persistent daughters with matching parent links and substantial mother overlap. Extrusion requires a recorded event, visible contraction, interior clearance and permanent loss checked against all 178 frames. Its scored time is the first absent frame. Horizontal mask runs `[row,left,right]` are inclusive in the stored PNG. For both endpoints, every survivor pair closer than six pixels must have at least eight unlabeled membrane pixels seeing just those two nonzero labels in a 3 × 3 neighborhood.

Candidate selection screened curated tracks for image-only recoverability, then optimized seed subsets to exclude ambiguous pairs and favor changed contacts and complete four-cell exchanges. Only the original annotations and camera geometry determine the scored answers. This is a solvability screen, not a held-out accuracy estimate. `tests/gt.json` and this directory are **not** copied into the environment or solution. Only movies, stills and local seed coordinates are in the image.

| Clip | Frames | Survivors | Divisions | T2 | Final | Lost | Gained | Four-cell motifs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 | 38 | 21 | 4 | 0 | 18 | 6 | 11 | 0 |
| 02 | 39 | 20 | 4 | 1 | 10 | 5 | 7 | 0 |
| 03 | 40 | 22 | 0 | 3 | 27 | 10 | 11 | 1 |
| 04 | 35 | 19 | 6 | 0 | 16 | 6 | 6 | 1 |
| 05 | 40 | 18 | 4 | 3 | 13 | 2 | 10 | 0 |
| 06 | 37 | 21 | 4 | 0 | 21 | 4 | 11 | 0 |
| 07 | 35 | 23 | 2 | 0 | 28 | 6 | 13 | 1 |
| 08 | 35 | 20 | 5 | 0 | 17 | 5 | 7 | 1 |
| Total | 299 | 164 | 29 | 7 | 150 | 44 | 76 | 4 |

A complete motif has one lost and one gained diagonal with all four cross-contacts preserved. Not every net change is a single irreversible T1. At least 22 of the reported changes still had the opposite, unambiguous state at the last movie frame. Uniform guessing without replacement for filenames, independent fair mirror bits and uniform angles gives probability `(1/144)^8 / (20! / 12!) ≈ 1.06 × 10⁻²⁷` even before any cell or edge checks.

## Image-only solution and negative controls

Local gain correction, 5–7 frame flow-aligned averaging and Hessian ridge enhancement precede geodesic watershed. Circular correlation over polar templates and scale hypotheses assigns stills to fields. Robust similarity fitting refines the pose. Motion-compensated shape overlap and interface turnover order the candidate stages. With just one foil, the solver calibrates changes against three overlapping visible intervals and compares residual motion as well. Tracking uses overlap assignment, persistent splits and contraction followed by absorption. Endpoint edges are measured independently; terminal interiors are estimated directly in the PNG.

Harbor Docker: oracle **1.000**, 14.63 s agent time (27 s job); nop **0.000**, no exceptions. Maximum circular error 1.103°, maximum event errors one frame for each fate, minimum distance to a non-instance pixel 6 px over all 222 submitted terminal points. An isolated 4-CPU, network-disabled run with only `solution/` and `assets/` supplied reproduced the Harbor answer byte-for-byte. No model trial is implied by these controls.

| Method | Snapshots | Poses | Cells | Edge sets | Clips | Reward |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 8 | 8 | 200 | 24 | 8 | 1 |
| Single-frame watershed + strongest correlation | 2 | 2 | 19 | 0 | 0 | 0 |
| Restored movie + strongest correlation | 2 | 2 | 62 | 8 | 2 | 0 |
| Full registration, single-frame tracking | 8 | 8 | 107 | 0 | 0 | 0 |

The negative controls have no label access. The last one isolates the effect of losing temporal restoration even with all poses correct. Reproduce and score separately:

```sh
for mode in single-correlation correlation single-tracking; do
  python -I "$T/authoring/ablate.py" "$mode" "$T/solution/track.py" "$T/environment/assets" "$OUT/$mode"
  VLE_WORKSPACE_DIR="$OUT/$mode" VLE_LOG_DIR="$OUT/$mode" bash "$T/tests/test.sh"
done
python -I "$T/authoring/check_verifier.py" /path/to/oracle/answer.json
```

The verifier regression suite checks exact decimal and circular boundaries, event tolerances, invalid types, duplicate and padded keys, duplicate unordered edges, missing/oversized/nonregular input and malformed JSON. All 47 verifier subprocesses exited normally with the expected reward.
