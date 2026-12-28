# Locate grazing contacts on a tactile pad

A robot pressed a spherical tip against a DIGIT elastomer pad. Reconstruct the **in-plane center of the probe** for each of 24 captures, in the physical bench frame. Then sort a specified subset along the bench X axis. Use only the supplied images and calibration; do not look up the source recordings or use external calibration data.

## Measurements

`/workspace/assets/` contains:

- `cal_01.png` through `cal_12.png`: interior presses in the same canonical 240×320 camera view (width × height). Every image contains a contact. No unloaded reference is available.
- `calibration.json`: the tip radius, nominal camera scale, measured bench coordinates of the reference presses under `calibration`, and a list `rank_subset` identifying the 16 contacts to sort.
- `probe_01.png` through `probe_24.png`: 320×320 exports from that same pad, each showing one physical press near an edge or corner.

The bench coordinates `x_mm` and `y_mm` use a single rigid frame defined by the calibration presses. Its origin and axes are **not** the camera origin and axes. Report continuous coordinates in millimeters. A probe center can lie outside the original field of view: do not clamp it to the image or confuse it with the brightest part of the contact. The tip has radius 2 mm. Colored illumination makes the observed changes depend on both surface orientation and location on the pad.

Each query has independent changes to camera presentation, not to the bench coordinates:

1. Each color channel has a smooth, spatially varying gain (affine in the canonical pixel coordinates) and a constant offset. Color channels are not permuted.
2. The image may be mirrored left to right, then rotated by an arbitrary angle about its center. The center maps to the center of the square export, with no scaling. Bilinear resampling, reflected border extension and cropping to the square can duplicate or obscure part of a contact. Reflections in the padding are not extra presses.

## Deliverable

Write `/workspace/answer.json` as one UTF-8 JSON object, at most 65,536 bytes, with exactly two keys:

- `probes`: an object containing **all 24** query stems (`probe_01` through `probe_24`, no extensions) exactly once. For each, provide exactly two finite JSON numbers, e.g. `{"x_mm": -3.218, "y_mm": 4.733}` (illustrative only). Strings and booleans are not numbers.
- `x_order`: an array of exactly the 16 string IDs in `rank_subset`, each once, ordered from **smallest to largest true bench `x_mm`**. There are no ties in the subset. This order is checked against the measured positions, not computed from your rounded estimates.

Use exact keys and identifiers. No extra fields, duplicate keys, or keys with leading or trailing whitespace. Object key order is immaterial. Use decimal or scientific notation with exponents from −999 through 999 inclusive.

**Binary scoring:** 1 only if the format is valid, every one of the 24 contacts satisfies both `|x_mm − true_x| ≤ 0.22 mm` and `|y_mm − true_y| ≤ 0.22 mm`, and `x_order` is exactly correct. Comparisons use exact decimal values with inclusive boundaries and no rounding of the submission. Otherwise the score is 0.
