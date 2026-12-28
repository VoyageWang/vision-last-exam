# Track the called ball and commit the interceptor

A robot must choose an interception point before a bouncing ball reaches the top of its arc. In each of sixteen trials, follow the **one ball designated at entry**. Predict where its centre will cross a fixed vertical gate after its first visible table bounce, and when. The gate is not painted in either view. Do not report the apex, the next bounce, the last visible point or a different ball that passes through the same image region.

## Evidence

Use only `/workspace/assets/`:

* `throw_01.mp4` through `throw_16.mp4` are early cutoffs. Each is a **superposition of three distinct real stereo event recordings** from the same stationary rig. Each recording is shifted in time as a unit, identically for both eyes. Their polarity intensities add with saturation. This is not a simultaneous physical three-ball experiment: trajectories can cross in projection without occlusion, collision or exchange of velocity. The two distractors need not bounce at the same time as the target.
* `/workspace/assets/queries.json` gives `[u, v]` for each query stem. This is a coarse **left-panel only** cue at the midpoint of frame 2 (5 ms), within 12 pixels of the target centre. Pixel centres are indexed from `(0, 0)` at the panel's top left, right and down positive. The cue identifies the ball, not a point to extrapolate from exactly. Track that identity through overlaps; there are no further cues.
* `ref_01.mp4` through `ref_06.mp4` are separate **single-ball** recordings that continue past the same gate. `/workspace/assets/calibration.json` gives their measured crossings, keyed by stem. All clips use the same two view transforms, timing and gauge. No camera matrices or rectification maps are supplied.

Each silent frame has two simultaneous 384 × 288 panels side by side. The views are not rectified and can be rotated, reflected, scaled and smoothly distorted. Blue represents ON activity, red OFF activity; both can occur in one pixel. Brightness encodes accumulated, spatially filtered changes, not scene intensity or a segmentation mask. The ball diameter is 50 mm.

Frame `i` (zero based) integrates the physical interval `[2i, 2i+2)` **milliseconds**. Playback is slowed down tenfold. Time zero is the start of the clip, **not** the bounce. Each query shows 204 ms, including the approach to the bounce and about 30–48% of the target's subsequent flight to the gate. The target crosses on that flight, before bouncing again.

The gate is a plane of constant horizontal bearing in the original left camera. Infer its projected trace and calibration from the references. `Y_mm` measures range into the gate (farther from the rig is larger); `Z_mm` is signed height relative to a fixed horizontal datum (positive up, not necessarily above the table). `t_hit_ms` is elapsed physical time to crossing. These local metric readings are reconstructed from full stereo event tracks, not external motion capture. Do not assume the image midpoint is the origin.

## Deliverable and scoring

Write **one** UTF-8 JSON object to `/workspace/answer.json` with exactly these keys:

* `throws`: an object with exactly the sixteen filename stems `throw_01` through `throw_16`. Each maps to an object with exactly three finite JSON numbers: `Y_mm`, `Z_mm`, `t_hit_ms`.
* `depth_order`, `height_order`, `arrival_order`: three arrays, each listing all sixteen query stems once, in strictly **increasing** order of `Y_mm`, `Z_mm`, `t_hit_ms`, respectively. Use elapsed times as though the clips began simultaneously. No ties.

For example, the shape of a single entry inside `throws` is `"throw_01": {"Y_mm": 1000.0, "Z_mm": -20.0, "t_hit_ms": 300.0}` (illustrative only). Submit no commentary or extra keys. The answer must be a regular file (no symlinks), at most 65,536 bytes, without a BOM, repeated keys or leading/trailing whitespace in keys. Each numeric token may have at most 128 characters and an explicit exponent of absolute value at most 1000. Strings, booleans and nonfinite constants are not numbers.

Reward is **1** only if all sixteen targets satisfy **every** inclusive absolute-error limit: `|ΔY_mm| ≤ 20`, `|ΔZ_mm| ≤ 15`, `|Δt_hit_ms| ≤ 6`, and all three orders are exactly correct and consistent with your submitted numbers. Comparisons use decimal values without rounding or additional epsilon. Any other result scores **0**.
