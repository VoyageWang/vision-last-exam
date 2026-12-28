# Jilin-1 traffic under cloud — 0.3.0

## Source and scope

D05 × Micro-Perception × silent video. The task tests whether a solver can preserve the identities of few-pixel moving cores in both camera and survey coordinates. It is not real-world geolocation.

Source: 苏晓雪 and 王万里, *Jilin-1 Satellite Video Single-Object Tracking Dataset*, v1.0.0, [Zenodo 24377322](https://doi.org/10.5281/zenodo.24377322), CC BY 4.0. See NOTICE for attribution, modifications and license. The source audit verified the four record MD5s, both archive SHA-256 values against the build report and all 28 entries of `SHA256SUMS.txt`. The archived manifest matched the separate download.

- Full ZIP SHA-256: `768af4292580d6b72ca60f3fcfff55ce01fd5f04c737d8601f4258eb089f1b22`
- Annotations ZIP SHA-256: `664d275e823333f42377ffa6399d992edf03e5c9a2a85a3fea501c5e27c676e3`

The original single-object boxes do not label these platoons. We use independent measurements of actual vehicle signatures in two of the source videos. No vehicle, road or landmark was inserted or moved relative to the scene. The weather, survey axes, local scale, camera and readout are simulated. The ten crops are not independent passes. An object can recur in another time window; the 60 designations are clip-local tracks, not 60 verified distinct physical vehicles.

| Clip | Source stem | Native frames inclusive (zero-based) | Grid |
|---|---|---:|---|
| 01 | Stabilization | 38–158 | C |
| 02 | Durango_Mexico_2015.11_02 | 71–191 | A |
| 03 | Stabilization | 10–130 | C |
| 04 | Durango_Mexico_2015.11_02 | 109–229 | F |
| 05 | Stabilization | 99–219 | C |
| 06 | Stabilization | 319–439 | D |
| 07 | Stabilization | 185–305 | C |
| 08 | Durango_Mexico_2015.11_02 | 116–236 | A |
| 09 | Stabilization | 226–346 | C |
| 10 | Stabilization | 270–390 | C |

All windows use unit stride at 25 Hz. Each has six seeds and six post-cover queries per seed. Selection included divided highways, a turning junction, opposing traffic and adjacent followers. Across the full native trajectories, 34 designations approach another seeded core within 18 grid pixels, 30 for at least ten samples. Minimum separation is 6.00 grid pixels. Additional unseeded traffic remains in view. B and E are different road/urban tiles from the same release, not additional views of the target groups.

## Independent metrology

From outside the extracted release, run `python3 -I /path/to/authoring/replay.py /path/to/extracted-release > replay.json` with NumPy and OpenCV. The argument contains `videos/`. No challenge MP4, prediction or stored answer is read. `controls.json` indexes the six survey crops by ROI, giving the source AVI, crop origin, dimension, scale, quarter-turn count and measured translations. Shifts are median static-feature motions sampled every fourth native frame and interpolated to the original clock. Clip controls give the window, seven sensor matrices, approximate source apertures and full-cover intervals. The apertures identify components on tracks traced in the native residuals; they are not scored centers.

For each active crop, form a temporal median from every fourth registered source frame. In the native grid subtract the median, then recenter a 4.5-pixel disk three times using positive excess above 40% of local peak. Apply the stored projections only after measurement. Derive parity from the determinants. Use rotated native coordinates for the sampled path, net displacement, first-to-last-query bearing and closest simultaneous pair, and physical elapsed time for the pooled rankings. Replay agreed on all discrete fields and within 6e-13 on all numbers.

## Image processing and privacy

Survey PNGs use inverted nonlinear local contrast (a saturating response on detail relative to a Gaussian low pass), spatially varying gain and a smooth illumination bias. Video uses cubic projective sampling of whole camera views, varying zoom, roll, pointing and foreshortening, with reflection fixed within a clip. Spatial gain, additive haze and translucent veil vary over time. Six octaves of interpolated noise modulate the soft edges and albedo of advecting cloud banks. The fields meander and morph, with blurred dark shadows displaced from the bright clouds. Occlusion is not encoded by a sentinel intensity or a linear mask.

We tested full opacity on a 13 × 13 elliptical footprint at each projected core before encoding. All tracks have two full-cover intervals, each 11–21 samples. At every seed and query the maximum thick-cloud opacity over the footprint is below 0.10. In 96 frames the fraction of the view above half opacity is 50–75%; five of these are query frames with 60–67% cover. Minimum core-to-edge clearance is over 23 sensor pixels.

Ten silent full-range monochrome H.264 streams (neutral chroma, CRF 7, 320 × 288, 121 frames each) play at 12.5 fps. No decoded luma is zero. The six grayscale PNGs contain only IHDR, IDAT and IEND. There are no audio, location, descriptive, source or URL tags; MP4 retains only standard container/stream identifiers. The 17 public files total 20,711,961 bytes. YuNet 2023mar, threshold 0.50, on every decoded frame and map at native scale and 2× linear enlargement: 2,432 evaluations, zero detections. Survey orientation and whole-frame display settings were selected before the final scan; no detections were excluded.

## Blind solution and checks

The solver only reads the public survey and rasters. It tests both parities across all tiles with gradient descriptors. Reliable map homographies anchor a cubic time spline over a lattice, corrected by short-range optical flow and robust local-contrast alignment. It warps frame neighborhoods to ground coordinates, takes a temporal median of locally normalized detail and regularizes low-support pixels with survey structure. It estimates subpixel positive cores, fits forward and backward tracklets and compares velocity change, integrated endpoint velocities, radiance, support and prior displacement. Hungarian assignment gives distinct outgoing hypotheses at each fix. No tile assignments, track IDs, native apertures, control projections or weather schedules are supplied to the solver.

A network-disabled Docker run limited to four CPUs, with only the public assets and solution mounted as inputs, took under 24 seconds. The 360 positions and all 60 sets of motion measurements passed. Maximum errors were below 0.745 px, 0.448 m sampled path, 0.448 m net and 1.12° heading. These are respectively below 34%, 13%, 21% and 25% of the inclusive tolerances. All discrete fields matched. The smallest gap between the best and second-best distinct pairs is 1.82 grid pixels. Even the largest separation error across **all** simultaneous query pairs in any clip was below 33% of that clip's winner gap. The tightest adjacent reference speeds differ by 0.0646 m/s or more. The verifier parses bounded decimals and compares exact fractions, including squared Euclidean errors; malformed and boundary tests cover exact equality, infinitesimal excess, heading wrap, invalid numbers, keys, file types and wrong-length regional lists.

## Ablation results

Blind Docker runs used the same assets, without verifier or authoring inputs. Each method produced a full submission graded separately by the binary verifier. Hits are within 2.2 sensor pixels out of 360. All requested samples follow at least one cloud gap.

| Method | Hits | Reward |
|---|---:|---:|
| Raw survey subtraction after blind registration, nearest peak | 10 | 0 |
| Raw subtraction with constant-velocity prediction and nearest peak | 78 | 0 |
| Seed-window velocity extrapolation alone | 78 | 0 |
| Nearest previous ground position at query epochs | 121 | 0 |
| Framewise constant velocity + nearest neighbor on stabilized peaks | 39 | 0 |
| Per-frame SIFT on the published tones, no temporal model | 0 | 0 |
| Per-frame SIFT after reversing polarity, single-frame peaks | 28 | 0 |
| Query-only velocity updates on the full solver's candidate sets | 359 | 0 |

The framewise tracker updates on every available peak set, coasts over missing frames and has no appearance test or exclusivity. The last, stronger control fits velocity over the seed and next five frames, ignores intervening detections and snaps only at the requested epochs. It nearly succeeds, but misses a fix and fails exact grading. Thus the high miss rates of the simpler baselines do not extend to every tracker with access to the full temporal front end. Per-frame tests granted the correct blind map and parity, required 12 RANSAC inliers, and held sensor positions on registration failure. Raw SIFT failed this gate on all 60 query images. Even reversing polarity left only six inliers in the second query of clip 03. These are algorithmic controls, not an independent language-model evaluation.
