# Real stereo event interception — v2 (0.2.0)

## Source and scope

Marco Monforte, Luna Gava, Massimiliano Iacono, Arren Glover and Chiara Bartolozzi, [Fast Trajectory End-Point Prediction with Event Cameras for Reactive Robot Control](https://doi.org/10.5281/zenodo.7868215), Zenodo, CC BY 4.0. See NOTICE and [paper](https://arxiv.org/abs/2302.13796) (ATIS, table bounce, 25 mm ball radius). The original paper estimates height and time. This task defines its own stereo gate and adds multi-object association. It does not reproduce the original robot gripper calibration.

Only [real_trajs.zip](https://zenodo.org/records/7868215/files/real_trajs.zip) was used. Size 77,813,315 bytes; verified MD5 `6a7c110b9d746ab3567363481d58bc64`; SHA-256 `4163670f9e81c7d0ff286e84ef5432f8c4e3aa2d6cc9a621e460bbb4af682040`. There are 310 `real_trajs/<id>/binaryevents.log` files (142,942,112 bytes of logs) and no separate Vicon/OptiTrack tracks, intrinsics, extrinsics, release times or impact labels. Logs 1–138 have only one usable event view. Logs 139–310 contain paired event views on the same clock. Only these 172 real recordings entered the v2 pipeline.

Decoding follows the [bimvee IIT YARP reader](https://github.com/event-driven-robotics/bimvee/blob/master/bimvee/importIitYarp.py): little-endian uint32 pairs, wrapping tick count (80 ns), inverted polarity bit, x bits 1–11, y bits 12–21 and channel bit 22. Reject IMU/non-DVS words and addresses outside 304 × 240. Recorded sensor noise and asymmetric polarity trails are retained in the field of view. No synthetic trajectories, simulated balls, artificial occlusions or audio.

## Gate readings and data separation

* `tracks.py` fits moving circles robustly in 8 ms windows using continuous timestamps, then filters inconsistent stereo pairs. `gate.py` locates the table rebound. Near a fixed left-camera bearing (native column 48), it requires reliable measurements on **both sides** of the gate. Local quadratic interpolation over ±14 columns estimates time, row, disparity and mean limb radius from full original tracks. No query label is extrapolated from the public prefix.
* The 52 logs in `gate.CALIBRATION` are disjoint from all 54 published source logs. They fit effective angular radius against horizontal disparity, row and squared row (0.06636 px RMS residual). The 25 mm radius establishes local mm/pixel. Depth Y uses a nominal 300 px focal distance times this scale; Z uses the upward offset from row 100 times this scale. These are operational local gauge readings, **not** factory-calibrated absolute distances or independently verified motion capture. The strict ranks refer to the stored measurements, not metrology-grade physical separation. Time is relative to the first bin. Readings are rounded to 0.01 in their units.
* `render.REF` and `render.SCENES` are the reproducible split and time offsets. Each scene lists the target first, then the crossing distractor, then the other distractor. A negative offset means that recording's bounce preceded the clip. Each of 48 query components and six references comes from a different log. Query selection was screened for close passes, measurable separations and blind-solver feasibility; this is a curated challenge, not an unbiased population estimate. No labels or per-query parameters were embedded in solver code. The agent image contains only the 22 MP4s and two public manifests as task inputs.

## Continuous resampling and superposition

Each real event samples its finite sensor aperture independently (uniform ±0.5 native pixels in each coordinate, deterministic per-log RNG for replication). A floating-point projective denominator and smooth radial factor precede rotations of +0.193/−0.254 rad, scales of 1.137/1.093, and a horizontal reflection of the second view. Pixel values are Gaussian splats (σ = 0.78 output pixels, 6 × 6 support), not rounded centre assignments. The fixed 384 × 288 panels crop incomplete splats at their margins. No integer lifting shears remain. A photosite no longer maps to a single repeated output centre.

In a query, each recording is shifted in time identically for its two eyes, without spatial displacement or time stretching. Three real streams are summed with saturation separately for blue ON and red OFF. The recordings were made independently: superposition does **not** imply physical collisions or mutual occlusion. Six single-ball references use the identical imaging pipeline and continue about 48 ms past the gate. All queries run for 102 bins of 2 ms (204 ms); the visible fraction of the rebound-to-gate arc ranges from 30.954% to 47.020%. `queries.json` contains only a left-view cue at 5 ms quantized to 12 px. `calibration.json` contains only the six reference readings.

`scene_audit.json` compares every decoded RGB frame with a fresh composition from raw logs. It also interpolates each individual source track at bin midpoints. The largest target-to-cue distance is 5.853 px; the nearest non-target is 19.147 px away or farther. All 16 designated passes bring the centres to within 5 px in **both** views at the same midpoint; the two balls are moving in opposite vertical directions. Eight passes occur before the target bounce and eight after. Closest approaches occur at 21–99 ms. Minimum truth gaps for depth, height and time are 3.61 mm, 2.85 mm and 2.42 ms.

## Lattice and media checks

`lattice.py` isolates unsaturated single-event PSFs by mass and peak shape, measures their subpixel centroids and applies even the private inverse warp. It tests native-coordinate fractional phases with a 64-bin FFT and complex phase autocorrelation at lags 1–16. For 5,885 left and 9,230 right samples, the maximum normalized harmonic (1–8) was 0.018992 and maximum lag correlation 0.020776. The fraction within 0.05 px of an integer was 9.62–10.27% per axis, consistent with the 10% uniform-phase expectation. The integer-phase positive control exceeds 0.99 for both statistics. See `lattice_audit.json`. These tests found no coherent native grid of the v1 kind; they do not prove impossibility of estimating any camera geometry.

The 768 × 288 lossless RGB H.264 clips have 3,157 frames at 50 playback fps (63.14 s). Total input bytes including JSON: 6,578,870. `audit.py` checks the video-only stream, generic codec/container tag allowlist, absence of location/EXIF/URL/source identifiers, and YuNet at threshold 0.50 on both original and 2× frames. During development a polarity rim in throw 10 triggered the detector at 2×. The third independent recording's time window was shifted by 32 ms; neither the target nor the crossing pair was modified. No masking or threshold change. `media_audit.json` records final per-clip counts, hashes and model digest: zero detections in 3,157 frames at each scale. Manual review of frames 5, 28 and 95 of every clip found no recognizable people. The final metadata and silent-stream checks passed. A separate blind run with all 22 clips renamed and both manifests shuffled preserved every prediction and order after mapping names back.

## Blind calibration, association and prediction

`solution/solve.sh` invokes `predict.py` in isolated Python mode. It reads only `/workspace/assets/`. In overlapping 8 ms windows it finds candidate annuli and robustly fits limb centre, radius and velocity. The reference hit times give six points whose principal axis identifies the projected gate. The height-to-depth ratio fixes vertical scale. A robust joint fit estimates relative second-order rectification, focal-length/baseline product and nuisance inverse-depth drift for each reference flight, anchored at the measured crossings. The resulting parallel-camera gauge has effective focal length 343.01 px and baseline 56.47 mm; reference post-bounce vertical epipolar residuals are 0.130 px median and 0.482 px p95. These are fitted effective parameters, not a claim of unique physical camera recovery.

Every left/right candidate pair is tested against the rectified fundamental matrix and disparity. A beam of bounce and launch hypotheses starts at the coarse left cue. Truncated costs allow missing detections at overlaps. Iterated ballistic fitting rescans associations before selecting an identity. Homogeneous stereo triangulation with fitted projection matrices supplies range, fused with apparent radius. Reference trajectories supply depth-dependent curvature and prefix forecast bias. The solver fits local velocity and position, forecasts the crossing and sorts the predictions independently along each axis.

## Measured performance

Harbor 0.31.0, Docker, 4 CPUs: oracle 1.000 (14.607 s agent, 28 s job), nop 0.000 (13 s job), zero exceptions. A separate 4-CPU container with networking disabled, without tests, source logs or authoring code, produced a byte-identical answer in 15.345 s including Docker startup. All 48 numbers passed, and depth, height and arrival permutations were correct and strictly consistent. Thresholds are unchanged from v1.

| Absolute error | Mean | Max | Inclusive limit | Max / limit |
|---|---:|---:|---:|---:|
| Y (mm) | 5.784 | 10.490 | 20 | 52.45% |
| Z (mm) | 3.242 | 7.027 | 15 | 46.85% |
| Time (ms) | 1.356 | 2.772 | 6 | 46.20% |

`ablate.py` scores every baseline's complete JSON using the production verifier. Nearest-neighbour gets one calibrated stereo initialization but no subsequent epipolar constraints. Linear extrapolation retains full association and depth. Monocular uses only the left nearest-neighbour positions, nominal image geometry and an uncalibrated quadratic. These are specific baselines, not a proof against all alternative solvers.

| Method | Targets within all limits | Correct orders | Reward |
|---|---:|---:|---:|
| Full stereo beam + triangulation | 16/16 | 3/3 | 1 |
| Global event centroid | 0/16 | 0/3 | 0 |
| Nearest 2-D blob per panel | 6/16 | 0/3 | 0 |
| Linear image extrapolation | 0/16 | 1/3 | 0 |
| Uncalibrated monocular | 0/16 | 0/3 | 0 |

`test_verifier.py` passes 102 shell-level cases, including decimal endpoints and ±1e−85 offsets, large exponents, a literal 10**400 integer, nested lists in orders, duplicate and padded keys, non-finite constants, nonregular files and missing answers. The VLE validator reports zero errors and warnings.

## Reproduction

Use a clean download directory; check the digest and extract only the numbered logs into a separate data directory. From the task root, `RAW` is the extracted `real_trajs` directory, `WORK` a scratch directory and `MODEL` the OpenCV `face_detection_yunet_2023mar.onnx` file. Rendering used Python 3.11, NumPy 2.4.6 and FFmpeg with libx264rgb. Different encoder builds can change file hashes.

```sh
python3 -IB authoring/tracks.py "$RAW" "$WORK/tracks.npz"
python3 -IB authoring/gate.py "$WORK/tracks.npz" "$WORK/labels.json"
python3 -IB authoring/render.py "$RAW" "$WORK/tracks.npz" "$WORK/labels.json" "$PWD"
python3 -IB authoring/check_scenes.py "$RAW" "$WORK/tracks.npz" "$WORK/labels.json" "$WORK/scenes.json"
python3 -IB authoring/lattice.py "$WORK/lattice.json"
python3 -IB authoring/audit.py "$MODEL" "$WORK/media.json" "$WORK/samples.png"
python3 authoring/test_verifier.py
python3 -IB authoring/ablate.py
```
