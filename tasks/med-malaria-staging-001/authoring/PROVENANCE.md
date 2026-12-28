# Thin-film staging: provenance and evidence (v2)

## Solvability Reason

The full fields retain the host outlines, chromatin, cytoplasmic arcs and pigment, and the separate atlas shows two examples of each stage. Comparing local red-channel contrast and red/green and blue/green differences exposes stained bodies; neighboring erythrocyte boundaries distinguish small intracellular rings from dot-like debris and platelets. The spatial extent and repetition of dark foci distinguish segmented clusters from irregular trophozoites, while elongated pigmented bodies and large uniform or lobulated nuclei distinguish crescents from leukocytes. The inclusive 30-pixel radius is below a typical cell radius at this scale, but accommodates eccentric inclusions and irregular host boundaries; the image-only solver's maximum matched error was 26.75 pixels or less.

## Independent ground truth

- [BBBC041v1](https://bbbc.broadinstitute.org/BBBC041), contributed by Jane Hung, expert developmental labels by Stefanie Lopes. Images and ground truth are **CC BY-NC-SA 3.0 Unported**. Use `malaria.zip` and concatenate `training.json` then `test.json` in archive order. The seven scored fields have zero-based indices 22, 41, 459, 478, 894, 941 and 961. Exclude whole fields containing any `difficult` object. Use each infected erythrocyte's expert category and box midpoint; red cells labeled uninfected and leukocytes are not targets. Two fields have only uninfected cells and a labeled leukocyte. Platelet-like specks and stain debris are visual distractors, not independently enumerated classes.
- [MP-IDB](https://github.com/andrealoddo/MP-IDB-The-Malaria-Parasite-Image-Database-for-Image-Processing-and-Analysis/tree/b556bddaf3a2bf6c6326eb8c615c467da72212ce), Loddo et al., [2019](https://doi.org/10.1007/978-3-030-13835-6_7), MIT. At this revision the scored image entries are 1457, 1461, 1462, 1464 and 1477 in the zero-based recursive Git tree. Use the matching expert `gt` mask and left-to-right stage codes. Threshold masks at 127 and retain connected components over 100 source pixels. The ring-only fields use every component; the mixed field has a crescent followed by a ring. Labels come from the source, never the solver.
- MP-IDB marks parasites rather than host outlines. Use the mask bounding midpoint for a crescent. For rings initialize at that midpoint, then refine the host center by four centroid updates inside a 38-pixel disc on the resized red-cell mask (Gaussian sigma 3 on R-G, threshold 52 for coral films or 28 for the brown film). This coordinate conversion is an authoring approximation, not a second clinical annotation. Reviewed magnified target crops, whole fields, host alignment and potential off-label stain clusters; rejected suspect or obscured cases. No independent clinical re-adjudication or patient-level disjointness is asserted.

The 12 unspliced fields contain 45 targets (22 rings, 21 trophozoites, one schizont, one gametocyte). Four fields contain multiple stages, including one three-stage field. Nine positive fields have 3-8 infected cells and one has two. The rare stages are represented, not balanced. Controls have fewer red cells than many positives. Stain regimes and stages are correlated, so this is not a validation study or a general clinical classifier.

## Preparation and separation

Start with the above indices in the order 961, 941, 894, 478, 459, 22, 41, 1457, 1461, 1462, 1464, 1477. Shuffle with Python `random.Random(20261228)` and draw `randrange(8)` per field from the same generator. Resize complete RGB images to 1440 by 1080 with Lanczos; scale coordinates by 0.9 (BBBC) or 1/1.8 (MP-IDB). Apply horizontal reflection, vertical reflection and transpose in that order for set bits 1, 2 and 4 respectively, transforming centers with the same operations. Re-encode losslessly as anonymous PNGs. Only IHDR, IDAT and IEND chunks remain. YuNet at default threshold 0.90 returned zero faces at native and half resolution.

Atlas rows use separate source images: MP-IDB indices 1467/1775 and 1802/1803, BBBC041 indices 993/1055, and MP-IDB indices 1514/1516. These eight examples are the only crops. `NOTICE` contains attribution and full license terms. Only `environment/assets` is copied to the workspace; the grader, authoring notes and solver are separate. Reference generation does not read solver predictions. Detection parameters and field selection were calibrated together; the oracle is not a held-out generalization result.

## Scoring and chance bound

The grader requires a complete stage-preserving bijection per image with no false positives or omissions. Even granting exact counts, a uniformly random first point in a positive image must land in the union of at most eight tolerance discs. Its probability is at most `8*pi*30^2/(1440*1080) = 0.01455` (under 1.46%, hence under 5%). Matching all other points and stages can only reduce that probability. This is a uniform-guess bound, not a prediction for an image-aware model.

## Offline ablations

| Method | Predictions | Exact fields | Binary reward |
| --- | ---: | ---: | ---: |
| Prompt-only: empty arrays for all fields | 0 | 2/12 | 0 |
| HSV connected components, all labeled ring | 86 | 0/12 | 0 |
| Same components, area-only staging | 86 | 0/12 | 0 |
| Previous v1 image solver on v2 | 64 | 1/12 | 0 |
| Current `solution/detect.py`, two identical runs | 45 | 12/12 | 1 |

OpenCV HSV bounds are (115,85,20) to (175,255,245), with a 3x3 opening. Keep up to the eight largest components per field of area 35-15000 pixels. The area baseline splits at 300, 1500 and 3300 pixels into ring, trophozoite, gametocyte and schizont. The reference solver reads only images and uses no weights, answer records or per-file exceptions. The verifier passed 39 separate invalid-input cases (zero reward, exit 0), reversed detection order, exact 30-pixel inclusion and a 30.000000000000001-pixel exclusion.

## Model evaluation scope

- **v1 baseline (archived):** Offline `gpt-6.3-astra` (`effort=xhigh`, `web_search=0`, 13m19s, 35 steps) scored `reward = 0` (`11/12` fields exact; all 17 locations right, one ring called a trophozoite).
- **v2 (submitted revision):** Offline Harbor `0.31.0` Codex harness with `openai/gpt-6.3-astra` (`effort=xhigh`, `web_search=0`, Docker) ran `25m25s` (`43` steps, `2.01M` input tokens / `8.64k` output tokens) and scored **`reward = 0.0`** (`7/12` fields exact, `44/45` cell locations, `30/45` exact stage-and-location matches; missed one infected cell in `smear_02`, added one false positive in `smear_06`, and misclassified multiple pigmented trophozoites as schizonts across `smear_02`, `smear_03`, `smear_06`, `smear_07`, and `smear_09`).
