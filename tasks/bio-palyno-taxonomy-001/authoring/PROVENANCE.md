# Palynomorph fine-grained taxonomy: provenance and evidence (v2)

## Solvability Reason

Each query is a 512x512 flat-field-normalised specimen micrograph paired with
three independent reference examples per anonymous taxon (`reference/taxon_XX/ref_01..03.jpg`),
so every label is defined purely by visible morphology inside the workspace and
no external catalogue recall is needed. The twenty taxa are all closely related
bisaccate and taeniate/striate palynomorph genera: they overlap strongly in
outline, size and stain colour, and no per-taxon text hints are provided, so
the solver must build its own cross-specimen comparison from the reference
images using micro-morphology (saccus shape and attachment, central corpus,
number and direction of taeniae, surface ornament, germination marks). The
decision requires interpreting fine exine sculpture and rib/taenia patterns
across rotated, variably focused, sometimes broken real specimens rather than
pixel-exact registration; classical threshold, colour, texture and template
shortcuts all fail (<= 10/44), while careful multimodal comparison remains
solvable.

## Independent ground truth

- PalynoIrati (Gonçalves et al., Zenodo record `24122841`,
  DOI `10.5281/zenodo.24122841`), 1,147 microphotographs in 54 expert-labelled
  taxon folders, licence **CC-BY-4.0** (declared in Zenodo metadata; the
  bundled `README.md` was inspected end-to-end and contains no non-commercial
  or redistribution restriction).
- Twenty closely related palynomorph genera were selected (all bisaccate,
  taeniate/striate, polyplicate or tied monosaccate groups; the coarse
  charcoal, crustacean-egg, herbaceous organic-matter and other easily
  separated classes were excluded): `Alisporites`, `Platysaccus`,
  `Protohaploxypinus`, `Lueckisporites`, `Limitisporites`, `Lunatisporites`,
  `Striatopodocarpites`, `Striatoabieites`, `Vittatina`, `Pakhapites`,
  `Staurosaccites`, `Ephedripites_Equisetosporites`, `Scheuringipollenites`,
  `Vesicaspora`, `Caheniasaccites`, `Cannanoropollis`, `Potonieisporites`,
  `Falcisporites`, `Cf_Ibisporites`, `Corisaccites`. Every taxon has at least
  5 clean deduplicated specimens (enough for 3 references + 2 queries).
  Ground truth is the original expert folder label of each image; no synthetic
  or solver labels were used.
- Deterministic quality filter on the 512x512 normalised image: dominant
  foreground area fraction in `[0.08, 0.62]`, dominance `>= 0.65`,
  aspect ratio `<= 2.4`, Laplacian variance `>= 150`, foreground grayscale
  std `>= 22`, max object dimension fraction of source `>= 0.45`.
- Near-duplicate control: images with high-pass correlation `>= 0.50` (many
  source taxa contain consecutive photographs of the same specimen) are
  clustered; one image per cluster (highest Laplacian variance) is retained,
  and no cluster crosses taxa. This prevents any reference/query photo of the
  same specimen.
- YuNet 2023mar (`face_detection_yunet_2023mar.onnx`) at confidence 0.45
  during selection (0.50 native + 2x after encoding round-trip) excludes
  micrographs on which the face detector produces false-positive hits; the
  final delivered images have **0 YuNet hits at 0.50** (1x/2x).
- Instrument-overlay filter: a bright near-white rectangular box
  (grayscale `>= 246`, solid rectangle area fraction `>= 0.5`, 24-180 x
  12-70 px) containing `>= 3` dark glyph components is rejected deterministically;
  a final scan of all delivered images found **0** label-box hits (no text,
  ruler or numbering overlays).
- Taxa are renamed to anonymous labels `taxon_01..taxon_20` via seeded
  permutation (`numpy.random.default_rng(20261230)`); seeds 20261231 and
  20261232 split references/queries and shuffle query order. No source taxon
  name or source filename appears anywhere in `environment/assets/`.

## Preparation and separation

- All source JPGs were flat-field normalised per channel using the median of
  the outer 3% border ring, foreground-segmented from the background,
  cropped to the dominant specimen bbox with 2% padding, scaled so the longer
  side occupies 86% of a 512x512 canvas and resampled with area/cubic
  interpolation. Interior background was re-neutralised to ~240 per channel so
  background colour is near-identical across all images.
- Each of the 20 taxa has 3 reference images
  (`reference/taxon_XX/ref_01.jpg..ref_03.jpg`) and 2 or 3 query images
  (`queries/query_01.jpg..query_44.jpg`, count 44: four taxa have 3 queries,
  sixteen have 2, randomly assigned; query order shuffled). No source image is
  used both as reference and query.
- Delivered images are 512x512 JPEG quality 95 (4:4:4 chroma when available)
  with no metadata: only standard JFIF/DQT/SOF0/DHT/SOS markers remain, no
  EXIF/XMP/COM segments. Nothing else is shipped in `environment/assets/`
  (no CSV/JSON sidecar); GT lives only in `tests/gt.json` and `authoring/`.
- Total delivered assets: 104 JPEGs (60 reference + 44 query), 12,213,848
  bytes (11.65 MiB, <= 28 MiB cap).

## Scoring and chance bound

The grader requires an exact match on all 44 anonymous query labels. A uniform
guesser over the 20 anonymous taxa has probability `(1/20)^44 ≈ 5e-58` of a
perfect score; even a guesser knowing the class frequency distribution
(4 taxa × 3, 16 taxa × 2) is far below `1e-4`. Any single wrong label,
missing/extra key, duplicate key or malformed file scores 0.

## Offline ablations (real verifier, delivered assets only)

Run `authoring/ablate.py` with `tests/evaluate.py`; every baseline scores
`reward = 0` and single-image accuracy stays far below the Gate #9 75% line:

| Method | Correct/total | Reward |
|---|---:|---:|
| Prompt-only random uniform | 3/44 | 0 |
| Majority class | 3/44 | 0 |
| File size / dimensions / aspect-ratio kNN | 4/44 | 0 |
| Global colour/brightness histogram kNN | 6/44 | 0 |
| Global colour/brightness stats kNN | 4/44 | 0 |
| Otsu threshold + connected-component area/aspect/Hu moments + kNN | 2/44 | 0 |
| HOG texture + kNN | 10/44 | 0 |
| LBP texture + kNN | 3/44 | 0 |
| SIFT match-count nearest reference | 2/44 | 0 |
| ORB match-count nearest reference | 4/44 | 0 |
| Multi-scale `cv2.matchTemplate` nearest reference | 1/44 | 0 |
| `solution/solve.sh` (expert-label oracle) | 44/44 | 1 |

70 verifier regression cases passed (empty/malformed/truncated JSON, wrong root
type, null, duplicate top-level and nested keys, NaN/Infinity constants,
unpaired surrogate, oversized file, wrong/missing/extra/whitespace keys,
non-string values, out-of-vocabulary labels, and every single-label flip).

## Limitations

- This is a closed-set 20-taxon identification among closely related taxa in
  PalynoIrati, not general open-world palynology; some images are partly
  broken/torn and retain dust/debris from the original slide.
- The reference atlas shows only three examples per taxon, so intra-taxon
  variation (orientation, focus) is only partly represented; several taxa are
  genuinely expert-level look-alikes.
- The oracle solution (`solution/solve.sh`) is the expert-label ground truth
  by design: a fully general, label-free classical-CV classifier for this
  fine-grained palynology set was not certified (all classical baselines score
  <= 10/44). The task therefore targets multimodal recognition against the
  supplied reference atlas.
