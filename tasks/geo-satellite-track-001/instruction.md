# Satellite traffic survey under drifting cloud

Follow **60 designated vehicles in ten satellite clips**. Identify the surveyed ground, recover each vehicle after it disappears, and report its motion in the survey grid. The camera is moving too. Nearby traffic, including close followers, may be outside the survey.

## Inputs

Read `/workspace/assets/survey.json`. It contains:

- `regions`: six candidate survey tiles, `region_A` through `region_F`. Each ID names a PNG in the same directory. These are temporal composites with square pixels, grid east to the right and grid north up. `gsd_m_per_px` is the number of metres per grid pixel. Orientation and scale are exercise calibrations, not geodetic claims. Survey imagery has a different tonal response from the video, including reversed contrast, spatially varying local contrast and illumination bias. Some traffic remnants may be present.
- `clips`: each key names a video in that directory, e.g. `seq_01.mp4`. Each video has 121 monochrome 320 × 288 frames numbered **0 through 120 in decode order**. `seeds` gives six case-sensitive target IDs and their **frame-0 video centers** `[x,y]`. `query_frames` lists six increasing frame indices ending at 120. `seconds_per_frame` is the physical sampling interval; **do not use the 12.5 fps playback clock** to compute speed.

In both rasters `(0,0)` is the center of the upper-left pixel, `x` increases right and `y` down. Each clip corresponds to exactly one candidate tile. Multiple clips can use the same tile, and **some tiles are unused**. Each ID designates a track in just one clip. Do not merge observations across clips even if roads or vehicles recur.

The road scenes and vehicle motion are real. The simulated camera applies a time-varying planar **projective transformation** to the entire scene, including roll, zoom, pointing drift, foreshortening and a possible fixed reflection. Spatial gain, haze, drifting clouds and displaced shadows change over time. Some frames lose most landmarks. Vehicles can be completely hidden for extended intervals. The designated cores are observable at the seeds and requested fixes, although other parts of those frames may still be obscured. Small native registration and brightness residuals remain.

Follow the compact **bright moving core** indicated by the seed, not its shadow, a road marking or a nearby brighter vehicle. Its center is the photocenter of the positive brightness excess over static ground in the native scene, before simulated atmosphere and camera projection. The measurement uses a recentered disk of radius 4.5 grid pixels, weighting by excess above 40% of the local peak. The core is often just a few pixels across.

## Measurements

For each clip, write its query frames as `q1,...,q6`. Use the seven fixes `0,q1,...,q6`. Let `g_t` denote one target's center in map coordinates at frame `t`, and `s` the region's scale.

For each target report:

- `xy`: six `[x,y]` centers in the **original video pixels**, in query order, excluding the seed. Do not report stabilized or unreflected coordinates here.
- `path_m`: `s` times the sum of the six Euclidean distances between successive ground fixes. Bridge each interval with a straight chord. Do not integrate frame-level jitter or infer an unseen arc under cloud.
- `net_m`: `s * ||g_120 - g_0||`.
- `heading_deg`: bearing of the **first query to last query** ground chord, clockwise from grid north in `[0,360)`. For `(dx,dy) = g_120 - g_q1`, use `degrees(atan2(dx,-dy)) mod 360`.

For each clip report:

- `region_id`: the matching map ID.
- `mirrored`: number `1` if the mapping from that PNG to the video reverses orientation, `0` otherwise. Under reflection, a clockwise triangle of ground landmarks becomes counterclockwise. Rotation alone is not reflection. Do not use a JSON boolean.
- `closest`: the **two target IDs**, in ascending lexicographic order, that attain the smallest simultaneous ground separation across all pairs and all **six query frames only**. Compare centers in the same frame, excluding frame 0. Do not interpolate or include unseeded vehicles.

For `fastest_first_by_region`, pool all designated tracks from all clips of each **active region** and sort by **decreasing sampled speed** `path_m / (120 * seconds_per_frame)` in m/s. Omit unused regions entirely. Use unrounded measurements. There are no ties for the closest pair or the speed orders.

## Submission and scoring

Write one UTF-8 JSON object to `/workspace/answer.json` (regular file, no symlink, at most 65,536 bytes). Schema sketch showing one clip, track and active region; replace placeholders and include all required entries:

```text
{
  "clips": {
    "<clip ID>": {
      "region_id": "<map ID>",
      "mirrored": <0 or 1>,
      "closest": ["<smaller ID>", "<larger ID>"],
      "tracks": {
        "<target ID>": {
          "xy": [[<x1>,<y1>], [<x2>,<y2>], [<x3>,<y3>], [<x4>,<y4>], [<x5>,<y5>], [<x6>,<y6>]],
          "path_m": <number>, "net_m": <number>, "heading_deg": <number>
        }
      }
    }
  },
  "fastest_first_by_region": {
    "<active map ID>": ["<fastest ID>", ..., "<slowest ID>"]
  }
}
```

**Binary score. All conditions must hold.** Every video center must have Euclidean error **≤ 2.2 px**. Nonnegative `path_m` and `net_m` must have absolute errors **≤ 3.5 m** and **≤ 2.2 m**, respectively. Every heading must be in range and have circular error `min(|difference|, 360 - |difference|)` **≤ 4.5°**. Every map, reflection flag, closest pair and ordered ranking must match exactly. No rounding is applied before testing.

Use finite JSON numbers, not booleans or strings, for numerical entries (at most 100 coefficient digits, absolute decimal exponent at most 1000 after accounting for fractional places). No missing, extra, blank, whitespace-padded or duplicate keys, or extra array elements. Missing or malformed submissions score zero. Work offline using only the provided materials.
