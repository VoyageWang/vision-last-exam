# Handwriting attribution, v0.3.0 — internal research candidate

## Source and truth

Firemaker, Schomaker & Vuurpijl, [Zenodo 1194612](https://doi.org/10.5281/zenodo.1194612). The downloaded `firemaker.tgz` (362,485,462 bytes, MD5 `c87527c74e3c5cf75961abedeca4c499`) contained 250 writers × four TIFFs. The source audit verified all 1,000 against the supplied MD5 list. Only the first three copy conditions are used: P1 ordinary, P2 uppercase, P3 deliberately changed style. The conditions are collection instructions, not guarantees that every character has a particular shape. The passages differ by condition. Names and dates in the fragments are part of the copy text, not transcriptions of participant information fields.

The source page stem consists of the writer identifier followed by a two-digit condition code. Join P2 and P3 to P1 on the writer identifier, then translate to the independently shuffled filenames. That join, **not the optimizer**, defines `tests/gt.json`. The local source manifest holds the page stem, MD5, geometry, inversion and PNG SHA-256 per output. `replay.py` independently verified all 60 pixel arrays and 32 links from the TIFFs and manifest. No raw form, demographic table, source lookup or mapping of filenames to original identifiers is included in the environment. Handwriting itself may be identifying. **See NOTICE before any distribution**: the CC BY 4.0 record and more restrictive archive README need rights clarification.

## Construction

The controlled project workspace retains `analysis_03_forensics/writer_v3/` with `cache.py`, `search.py`, `choose.py`, `refine.py`, frozen target list `clean3_.json`, `assemble.py`, all 234 distractor ranks in `ranking.json`, and `sources.json`. The preprocessing input is `materials/17_forensics_writer_attr/`, including the original 300dpi tree and audited projection peaks in `audit/inventory.json`. Keep the private records separate from blind workspaces.

1. For each of the 750 verified P1–P3 pages use NumPy `default_rng([928366, int(page_stem)])`. Draw independent uniform angle and isotropic scale in [-2.5,2.5] degrees and [0.92,1.08]. Warp the entire 2480 × 3507 grayscale page around (1240,1753), cubic interpolation, white exterior. Do **not** warp a pre-cut strip.
2. For each candidate line, draw a fresh integer left coordinate in [806,1074]. Project its detected centerline through the affine map and evaluate at left + 384. Take an axis-aligned 768 × 104 window centered vertically there. Rank by ink count below 160, giving zero quality if either outer 170-pixel band contains at most 160 ink pixels. Place the four densest windows in line order, thresholded to 0/255, at rows 12, 140, 268, 396 of a white 768 × 512 canvas. This removes rotated clipping edges and aligned original line starts, not genuine repeated letter shapes or the slope of the writing. Adjacent line remnants can occur.
3. For each proposed target cohort, compute upright P1-to-P1 squared Euclidean distances separately on Hinge and Quill square-root descriptors. Divide each by its median over the full 250 × 250 matrix (including diagonal), sum with weights 1 and 0.5. For every other writer take the minimum distance to the 16 targets. Retain exactly ranks 1–12 of 234, **without filtering that ranking**. The selected distances range from 0.29719115 to 0.40621630; rank 13 is 0.40917384. These are the closest by this metric, not necessarily the most confusing under other models. The nearest targets are concentrated on three writers.
4. Search used source labels to screen cohorts for a correct, separated joint optimum and weak independent assignments. After visual P2 review two proposed writers were replaced and the entire nearest-neighbor ranking recomputed. Results are for this selected instance, not generalization estimates. Permute targets followed by ranked distractors for P1, and targets for P2 and P3 independently (`default_rng([1930487,g])`, zero-based group index). For each queried group sample eight of 16 positions without replacement with `default_rng([581200,g])`; turn each selected whole raster 180 degrees. This gives each position probability 1/2 within a balanced group. Use PNG compression 9 and common modification time.

## Blind reconstruction and uniqueness

`solution/solve.sh` embeds `reference_solver.py`; its only evidence inputs are the 60 public PNGs. Test both raster orientations for every questioned image. For each view minimize row-projection entropy over 41 deskew angles, estimate a regularized scale from area / contour length, and extract multiscale contour Hinge (24 × 24 at four arm lengths) and a Quill-like joint axial direction / ridge width histogram (18 × 16). For each group pair and descriptor, normalize squared distances by the median of the per-image-pair orientation minima. Fuse Hinge + 0.5 Quill. For each triple sum all three pair costs **before** minimizing over the four consistent orientation combinations. Because each questioned specimen occurs once, the selected triple determines its orientation hypothesis globally. Physical scan orientation is not scored.

Minimize the total with 7,168 binary variables, 28 reference constraints at most one, and 16 + 16 specimen constraints exactly one. SciPy MILP uses zero relative MIP gap. Re-solve with at most 15 of the 16 winning triples allowed. This excludes the entire winning attribution, not other orientations of it. The positive gap certifies uniqueness of the **links under this objective**, not forensic certainty or uniqueness of latent orientations.

| Quill weight | Best | Second distinct attribution | Gap | Links |
|---:|---:|---:|---:|---:|
|0.45|51.17827010|51.29338746|0.11511736|32/32|
|0.50|52.84464420|52.96833848|0.12369428|32/32|
|0.55|54.51101831|54.64328950|0.13227119|32/32|

| Final PNG control | P2 → P1 | P3 → P1 | Reward |
|---|---:|---:|---:|
|Independent nearest neighbors|7|4|0|
|Independent rectangular Hungarian|8|5|0|
|Shared subset, only two pair costs|14|11|0|
|Joint MILP|16|16|1|

The third control uses an augmented linear assignment with a zero-cost self-edge for unused references. It enforces the shared set and both injections but omits the P2–P3 distance. Unlike the independent controls it passes structural grading, yet still misses seven links.

## Local reproduction and checks

With Python, NumPy, SciPy, OpenCV and an external audit output directory, run from the task root (pass trusted absolute paths; use a fresh workspace containing only a copy of `environment/assets`):

```sh
python3 -I -B authoring/replay.py "$FIREMAKER_300DPI" "$PRIVATE_SOURCES_JSON"
python3 -I -B authoring/audit.py "$YUNET_2023MAR_ONNX" "$AUDIT_OUT"
python3 -I -B authoring/test_grader.py "$AUDIT_OUT"
VLE_WORKSPACE_DIR="$WORK" bash solution/solve.sh
VLE_WORKSPACE_DIR="$WORK" VLE_LOG_DIR="$LOGS" bash tests/test.sh
```

`checks.json` records SHA-256 hashes and measured results. All 60 unique 8-bit grayscale PNGs have only 0/255 levels and IHDR/IDAT/IEND chunks, 526,672 bytes total. YuNet 2023mar at 0.6 confidence detected no faces across 120 views (as delivered and turned 180 degrees). Contact sheets were reviewed for form fields, identifiers, margins and faces. The real verifier passed 49 negative and 3 positive cases including the independent controls, shared-set control, malformed inputs, collisions, wrong but valid injections and the inclusive size limit.

Local Python 3.10, NumPy 2.2.6, SciPy 1.15.3, OpenCV 5.0.0: three fresh `solve.sh` runs took 3.529, 3.444 and 3.440 seconds, all reward 1. The standalone solver also matched the source-derived JSON byte for byte. These were local entry-point tests, not container timings or a frontier-model evaluation.
