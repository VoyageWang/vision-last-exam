# DIGIT grazing-contact localization — revision 2

## Source and scope

Rohan Kota, *3D Cal Datasets (py3DCal)* v2.0.0 (2026), [Zenodo 18462608](https://doi.org/10.5281/zenodo.18462608), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See NOTICE and the [acquisition paper](https://arxiv.org/abs/2511.03078). Used `digit_calibration_data.tar.gz`, 2,988,109,869 bytes, verified against Zenodo MD5 `c12783efef7d57b2b8df25a4cde6e1bc`. No pretrained weights. Metadata: DIGIT, nominally 18 pixels/mm, 2 mm spherical probe radius.

The archive has 36,630 frames at 1,221 robot locations. The normal setting varies with position as part of the acquisition schedule. It is not a separate depth sweep at each site. Revision 2 removes this confound entirely: there is no depth target, depth calibration, compensation fit, or depth-derived ordering. Only planar robot coordinates and their order are scored. Camera rotation, reflection and gain are unscored nuisance transformations, not ground truth. No additional physical contacts are synthesized.

`build.py` lists the selected CSV row IDs and query transformation seeds. The builder checks the original filename prefix and both coordinates against `annotations.csv` and `probe_data.csv`. It maps every robot position into the **same bench frame** by subtracting (7.84, 9.12) mm then applying a planar rotation of +31.72°. This rigid transform preserves physical distances. Public calibration labels and private query labels use the same eight-decimal serialization; extra digits avoid numerical ambiguity, not a claim about robot accuracy. The 16-element order is derived solely from increasing transformed X, with no ties (minimum separation about 0.10045 mm).

## Visual selection and changes

We inspected one frame per location and screened edge sites for visible, recoverable contact evidence under different export conditions. All 36 locations are distinct. The 12 canonical calibration presses are interior: their nominal centers are at least a probe radius from the source image boundary. All 24 queries are edge or corner presses: the nominal 36 px radius disk intersects the original frame boundary, and 11 centers are already **outside** the original 240×320 view according to the source pixel annotations. These are nominal projected disks, not measurements of the deformed contact patch. The set includes dim, strongly asymmetric lobes. Locations and nuisance realizations were curated using development errors to ensure a blind solution with margin and discriminative ablations. Results describe this fixed task, not an unbiased estimate over the archive.

Each query uses independent channel gains `1 + 0.13a + 0.15b u + 0.15c v` and offsets `18d` in 8-bit intensity units, with normalized canonical pixel coordinates and coefficients in [−1,1]. The augmentation mimics lighting drift; it is not a recorded voltage measurement. A possible horizontal mirror precedes a full-circle rotation about the camera center. The export is bilinearly sampled on a centered 320×320 canvas with reflected extension. This can both clip and repeat parts of the pad. PNG encoding is lossless after the change of view. No unloaded pad, query labels, acquisition filenames, lattice hints, lighting vectors, pose metadata or seeds are shipped in the Docker image.

## Blind continuous solution

`solution/solve.sh` embeds `reference_solver.py` verbatim. It reads only the released assets and writes the submission. No source archive, private labels, external models, query-index calibration or coordinate snapping is used.

1. Estimate a shared background by taking the median of loaded reference views. Search the two reflection parities and continuous angle by robust multiscale registration of band-pass texture. Exclude pixels lost from the original rectangle.
2. Fit gain planes plus offsets independently by robust regression against that background, then invert them. Estimate the rigid image-to-bench mapping by orthogonal Procrustes on the calibration contacts using the nominal scale.
3. Initialize the contact with locally weighted three-channel correlation, normalizing by the visible part of each candidate footprint. Permit off-canvas centers.
4. Learn a spatially weighted quadratic inverse photometric mapping from three-channel changes to transverse unit-normal components on the interior of known spherical tips. For pixel `p`, radius `R` and inward transverse normal `n`, the center vote is `p + R n`. Refine by damped least squares with a nuisance contrast estimate on the visible cap, then transfer the continuous result into bench coordinates. Order only the indicated subset by predicted bench X.

## Reproduction and validation

Use an isolated Python with NumPy, OpenCV and Pillow (builder: NumPy 2.2.6 and OpenCV 5.0.0), from the task root. Use separate fresh paths for raw files and reconstructed output. The verifier suite itself requires only Python's standard library and Bash.

```sh
python3 -I authoring/extract.py "$ARCHIVE" "$RAW"
python3 -I authoring/build.py "$RAW" "$REBUILT"
diff -qr environment/assets "$REBUILT/environment/assets"
cmp tests/gt.json "$REBUILT/tests/gt.json"
python3 -I authoring/audit.py "$YUNET_ONNX"
OPENBLAS_NUM_THREADS=1 python3 -I authoring/ablate.py
python3 authoring/test_verifier.py
```

The public files total 3,755,853 bytes. `audit.json` includes SHA-256 hashes and all YuNet 2023mar counts: 0 detections on 36 originals and 36 twofold enlargements (score 0.50, NMS 0.30). Visual inspection showed only the pad. Only IHDR, IDAT and IEND occur, with no trailing bytes, EXIF, GPS, text or URLs. No audio.

The evaluator compares decimal inputs directly to short trusted bounds, without rounding long submissions. The 110 black-box cases include both sides of both inclusive boundaries, 90-place deviations, huge integers, non-finite constants, malformed orders, padded and duplicate keys, encoding and size limits. Controlled ablations use the production grader, with order recomputed from each variant's predictions:

| Method | Positions passing both axes | Order | Reward |
|---|---:|---|---:|
| Registered raw difference centroid | 0/24 | wrong | 0 |
| Drift-corrected template only, before normal extrapolation | 14/24 | wrong | 0 |
| Full localization without query drift compensation | 0/24 | wrong | 0 |
| Raw background correlation replacing texture registration | 7/24 | wrong | 0 |
| Full photometric solver | 24/24 | exact | 1 |

The network-disabled 4-CPU Docker run took 2.55 s. Maximum absolute errors were 0.09840 mm in X and 0.10346 mm in Y, each below half the inclusive 0.22 mm per-axis tolerance. These are errors relative to the archived robot positions, not independent metrology of the gel surface.

Harbor Docker verification (4 CPUs): oracle 1.000 (2.603 s agent execution), nop 0.000; one completed trial each, no exceptions.
