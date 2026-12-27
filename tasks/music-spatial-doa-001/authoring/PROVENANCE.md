# Author audit: music-spatial-doa-001 v0.3.0

## Source and construction

Sony-TAu Realistic Spatial Soundscapes 2023 (STARSS23), development split, [Zenodo 10.5281/zenodo.23735039](https://doi.org/10.5281/zenodo.23735039). See `NOTICE` for credits and the MIT license, copyright 2023 SONY and Tampere University. Match `video_dev.zip`, `foa_dev.zip` and `metadata_dev.zip` by full stem. Room 1 is room21 (dev-train-sony); room 2 is room24 (dev-test-sony). Speech, door sounds and other activity can overlap; room24 mixes 013 and 014 include class 8 background music. These are natural scenes, not isolated stems or synthetic mixtures.

The table is in construction order. Indices are zero-based; intervals are half-open. Each frame index begins 90 consecutive frames. Sample indices are per channel. The tick column is the annotated joint interval within the WAV, not clipped again to the video. The final column is the minimum off-screen angular margin over those ticks, in degrees. The six rows without video are disjoint same-room decoys, each with overlapping bell and fan labels. The two filename permutations and the five mirrors were drawn separately, subject to privacy screening.

| Video | WAV | Source | PCM samples | Joint ticks | Frame | Registered x,y | Scale | Flip | Visible | Gap |
|---|---|---|---|---|---:|---|---:|---|---|---:|
| 04 | 14 | fold3_room21_mix027 | [292800,400800) | [155,167) | 399 | 1033,594 | 0.926069 | Y | bell | 29.6875 |
| 02 | 04 | fold3_room21_mix027 | [825600,933600) | [363,384) | 1043 | 1023,592 | 1.174007 | N | bell | 27.8125 |
| 10 | 12 | fold3_room21_mix027 | [1202400,1310400) | [511,543) | 1517 | 1017,591 | 1.257183 | Y | bell | 25.6875 |
| 06 | 01 | fold3_room21_mix028 | [160800,268800) | [94,112) | 235 | 1163,586 | 0.935370 | N | bell | 48.0625 |
| 03 | 10 | fold3_room21_mix028 | [698400,806400) | [325,336) | 901 | 1151,628 | 1.048309 | N | bell | 45.8125 |
| 01 | 03 | fold3_room21_mix028 | [1298400,1406400) | [553,585) | 1633 | 1176,625 | 1.183590 | Y | bell | 50.5000 |
| 08 | 08 | fold3_room21_mix028 | [528000,636000) | [245,265) | 675 | 643,578 | 0.812730 | N | fan | 64.6122 |
| 09 | 16 | fold4_room24_mix003 | [196800,304800) | [107,127) | 282 | 777,576 | 0.838690 | Y | bell | 26.6875 |
| 07 | 15 | fold4_room24_mix003 | [1207200,1315200) | [515,548) | 1520 | 782,581 | 0.902830 | Y | bell | 27.6250 |
| 05 | 11 | fold4_room24_mix014 | [1730400,1838400) | [752,766) | 2196 | 977,563 | 0.908610 | N | bell | 27.7776 |
| — | 13 | fold3_room21_mix027 | [1778400,1886400) | — | — | — | — | — | — | — |
| — | 07 | fold3_room21_mix027 | [2301600,2409600) | — | — | — | — | — | — | — |
| — | 02 | fold3_room21_mix028 | [1418400,1526400) | — | — | — | — | — | — | — |
| — | 06 | fold3_room21_mix028 | [2020800,2128800) | — | — | — | — | — | — | — |
| — | 09 | fold4_room24_mix003 | [938400,1046400) | — | — | — | — | — | — | — |
| — | 05 | fold4_room24_mix013 | [458400,566400) | — | — | — | — | — | — | — |

### Camera

Reference 1: `fold3_room21_mix026`, frame 5, cyclic shift −5 columns, rows [690,862). Reference 2: `fold4_room24_mix004`, frame 120, cyclic shift −4 columns, rows [683,878). Small inter-session camera shifts were measured on static background features. Registered origin = raw origin + (−4,0) for mix027, +(7,−2) for mix014 and unchanged for mixes 028 and 003. These translations register window coordinates only; no edits to optical labels.

For each output center sample the raw panorama at raw origin + ((u+0.5)/s−0.5, (v+0.5)/s−0.5) in OpenCV index space using bicubic remap. Apply horizontal reflection last. Convert BGR to YUV420p before lossless libx264 QP 0; decoded YUV matched that master byte for byte. All videos are silent 320 × 192 at 2997/100 fps, 30.030 s aggregate to three decimals. Only assets are copied to the image: 29 files, 21,260,198 bytes. Uniform modification times, no source tags or cut timecodes.

### FOA and clocks

R = Rz(yaw) Ry(pitch) Rx(roll), right-handed active rotations acting on column vectors. The independently sampled angles in degrees are (−121.75490260820862, −23.707977955092275, 24.96208508723638) and (−97.76260646787071, −21.42289044157211, 26.898309591770527) for rooms 1 and 2. Every excerpt including distractors uses its room's R. Apply R transpose to the original XYZ (ACN indices 3,1,2), retaining W exactly. In PCM units add the difference of two successive uniform (108000,3) arrays from NumPy `default_rng(583190+i)` with zero-based table index i. Round to nearest and store W,Y,Z,X, 16-bit little-endian at 24 kHz. No clipping; maximum deviation from exact rotation <1.493 PCM units. FFmpeg-decoded payloads matched the prepared samples. A separate check compared all released WAVs against the original FOA masters.

## Independent targets

The common stem and cut establish pairing and offset: first frame / 29.97 minus first sample / 24000. Use the first active class 11 tick / 10 minus first sample / 24000 for bell onset. The 45 ticks of each matched WAV contain one contiguous bell interval and exactly one class 5 mechanical fan at each of those ticks. At least one such tick lies in the video. Sum OptiTrack unit vectors over shared ticks for each class separately, normalize and convert back to angles. Do not join by source index alone. Neither image measurements nor FOA predictions define these labels.

For each tick, map a tracked center to the 1920 × 960 panorama and subtract the registered window origin to obtain (u,v). Evaluate 0.1875 × max(−u, u−320/s, −v, v−192/s). For one class this is nonpositive throughout; for the other it is always at least 25.6875°. None of these windows crosses the panorama seam.

## Privacy and visual scope

OpenCV YuNet `face_detection_yunet_2023mar.onnx` (SHA-256 `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`), threshold 0.50 on all 900 decoded frames and both PNGs, native and bilinear 2×: **0 detections in 1,804 checks**. Visual review covered all ten 90-frame sheets, ten native-size sample strips and both references. Hands, lower bodies and feet can appear, but no faces, blurred heads or redaction blocks were seen. No masking or blur was applied. The reference strips use different sessions and do not identify the corresponding off-screen objects. No clip plus its reference directly shows the other target.

**Cross-clip limitation:** scenes are reused. Given correct registration, the fan visible in 08 provides a proxy for the hidden fans in the other six room 1 views, and the bell visible in 06 provides a proxy for the hidden bell in 08. These estimates can fall inside 10°; the per-clip off-screen property does not guarantee that each individual answer requires audio when all clips are considered together. Neither room 2 fan layout is presented as a visible anchor. The reference algorithm estimates both rays independently from each matched WAV, not by transferring a visible direction to another clip.

## Solvability Reason

Overlapping static texture permits multi-scale registration even when only a short bottom strip is common. Bell or pendulum motion and a footfall in the tower view constrain temporal matches; resonances, stationary spectral structure and a common rigid rotation resolve competing WAVs. Non-collinear anchor rays in both rooms support a weighted Wahba fit via SVD with determinant +1, and early bell intensity plus quiet-frame dipole covariance with intensity polarity give both microphone-frame rays. The maximum measured great-circle error of 5.632° leaves over 4° margin at the stricter 10° limit despite parallax, extended objects and reflections.

## Local verification

`reference_solver.py` and the Python embedded in `solution/solve.sh` read only the public assets at solve time. This is an author-developed solution tested on the released material, not a held-out difficulty measurement. Of 2,730 and 6 timing-feasible injections in the two resonance pools, the chosen assignments beat the next best by 1.139 and 2.224 cost units respectively. The unused files are not inferred from their names. All ten matches, rooms and mirror flags were correct. Maximum origin errors were 3 px on each axis and maximum scale error was 0.011931. Rotation errors were 3.2883° and 4.0514°; both determinants were 1 to numerical precision with Gram errors below 4e−15.

Absolute errors rounded for display only:

| Video | Offset (ms) | Onset (ms) | Bell (°) | Fan (°) |
|---|---:|---:|---:|---:|
| 01 | 31.38 | 0 | 0.962 | 1.999 |
| 02 | 37.13 | 50 | 3.481 | 2.791 |
| 03 | 7.47 | 50 | 0.917 | 2.324 |
| 04 | 17.85 | 0 | 1.064 | 3.973 |
| 05 | 44.82 | 0 | 4.716 | 5.632 |
| 06 | 9.41 | 0 | 1.002 | 2.835 |
| 07 | 35.28 | 100 | 2.978 | 1.252 |
| 08 | 16.67 | 50 | 5.240 | 2.027 |
| 09 | 17.44 | 50 | 3.373 | 3.301 |
| 10 | 24.42 | 50 | 3.896 | 2.101 |

Standalone `python:3.11-slim` Docker run, 4 CPUs, 8 GiB, network disabled: 5.52 s, peak child RSS 192,488 KiB, reward 1. Asset hashes matched the host; tests were copied in only after solving. A fresh no-answer container scored 0. Harbor CLI with a local Compose overlay reusing that built image offline also returned oracle 1 and nop 0, no exceptions. Host and Docker error reports agreed.

All 175 local checks matched expectations (36 positive, 139 negative). Independent filename cycling with inverse relabeling preserved reward 1. Swapping X/Y and replicating mono each yielded wrong rotations and reward 0. Reversed video, static frames and blank references scored 0; the first two produced no feasible solution and the last lacked a valid room set. All solver processes exited normally. Tests included distractor substitutions, non-injective matches, schema and type errors, duplicate and padded keys, non-finite and oversized inputs, symlinks, FIFO, matrix reflections and orthogonality, inclusive boundaries and just-outside values. No independent frontier-model result for v3 is claimed.
