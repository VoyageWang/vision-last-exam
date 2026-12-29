# Microalgae field localisation and typing: provenance

## Solvability Reason

Each field is a bright-field microfluidic-channel image where real algal cells appear as coloured bodies with clear edges and internal structure, while the hundreds of distractors are tiny faint dust specks, low-contrast out-of-focus blobs and straight grey channel lines. Comparing each pixel with a median background gives the local darkening (depth) of a candidate; combining depth with chroma, mean blue-green balance and component area separates true cells from debris without any colour-threshold-only rule. Relative size, warm/cool hue balance and internal granulation then assign the six species named on the separate morphology plate. The 25-pixel inclusive radius is well below the smallest target separation (107 pixels) but above the solver's maximum matched centre error (6.07 pixels).

## Independent ground truth

- VisAlgae 2023 "High-Throughput Algae Cell Detection" challenge dataset (Juntao Jiang; Kaggle `marquis03/high-throughput-algae-cell-detection`; arXiv:2505.20687), **Apache-2.0**. The 300-image test split contains 1,627 expert YOLO boxes over six species. Each delivered field is one complete test-split image resampled from 1920x1200 to 1440x900 (or transposed), then transformed by a seeded random D4 element; reference coordinates are the published box centres transformed with the same operation. No solver output is used for ground truth.
- Fifteen fields chosen from the test split for: all targets away from the upper and lower channel edges (at least 6% horizontally and 14% vertically from each border), 2-5 targets per field, at least two species per field, no overlapping boxes, and minimum centre separation above 100 px in the delivered images. Totals: 15 fields, 54 targets (Platymonas 7, Chlorella 12, Dunaliella salina 9, Effrenium 13, Porphyridium 6, Haematococcus 7); all 15 fields contain at least two species.
- The 6-row `atlas.png` uses two clear examples per species from independent test-split images not among the fifteen scored fields; these are the only crops.

Delivered field order (`field_01.png`–`field_15.png`) is randomly permuted with NumPy `default_rng(20261229)` so target counts (`[4, 4, 3, 3, 3, 4, 5, 5, 3, 4, 3, 4, 3, 4, 2]`, Spearman `rho = -0.043`) carry no monotonic or periodic cue; corresponding source stems are `00794 00798 00813 00785 00766 00797 00842 00762 00829 00801 00749 00815 00723 00830 00822`. Seeded D4 transform with NumPy `default_rng(20261228)`: per field `k=randint(4)` counter-clockwise quarter turns then optional horizontal flip. Only IHDR/IDAT/IEND PNG chunks remain; no metadata. YuNet 2023mar at 0.50 returned zero detections on all 16 PNGs at native and half resolution.

## Scoring and chance bound

The grader requires a complete species-preserving one-to-one matching per field with no false positives or omissions, Euclidean distance at most 25 px inclusive, using exact decimal arithmetic. Uniform guessing of even one cell's location within the field must fall in the union of at most five 25-px discs: `5*pi*25^2/(1440*900) = 0.00758` (<0.76%, hence under 5%); exact species and the remaining cells reduce this further. This is a uniform-guess bound, not a prediction for an image-aware model.

## Offline ablations

Run `authoring/ablate.py` with the real verifier logic:

| Method | Reward |
|---|---:|
| Prompt-only: empty arrays for all fields | 0 |
| HSV saturation connected components, all Platymonas | 0 |
| Otsu dark-pixel connected components, all Chlorella | 0 |
| Privileged oracle locations, area-only six-class classifier | 0 |
| `solution/detect.py`, two identical runs | 1 |

34 verifier regression checks passed: malformed/duplicate/oversized inputs, wrong types (strings, booleans, non-finite, out-of-range), missing/extra fields, altered species, tolerance boundary 25 inclusive and just above, reversed order accepted.

## Limitations and Frontier Model Self-Evaluation

No negative (empty) fields are included: the public challenge dataset contains no annotated empty fields, and sparse training images from the sibling 2022 challenge still contain unannotated cells, so they were not used. Fields are static photographs, not video of hands. Detection thresholds and the six-class rule were calibrated on these fields (the reference solver is not a held-out generalisation result).

- **Offline Harbor `0.31.0` Codex harness (`openai/gpt-6.3-astra`, `effort=xhigh`, `web_search=0`, Docker):** ran `52m 04s` (`46` ATIF steps, `3.26M` input tokens / `21.1k` output tokens) and scored **`reward = 0.0`** (`13/15` fields exact, `53/54` locations matched within `0.1–3.7 px`, `52/54` exact species+location matches: in `field_08.png` [originally `field_01.png` prior to field-order randomization], missed the true compact `Chlorella` at `(144.0, 464.6)` and misidentified a microfluidic background speck at `(101, 1021)` as `Chlorella`; in `field_12.png` [originally `field_07.png`], localized `(414.9, 333.0)` to `0.1 px` but misclassified the golden-brown dark-rimmed `Effrenium` as `Dunaliella salina`).
