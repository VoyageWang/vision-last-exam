# Follow a living epithelial sheet across an imaging gap

Eight silent movies show fields of developing fruit-fly epithelium. Bright membranes outline cells. The camera stops recording, then takes a still image after a dark interval. Identify that image among other exposures of the same tissue, recover the fate of every seeded cell and reconstruct the net changes in survivor contacts. The last movie frame is **not** the final state.

## Inputs and acquisition

Use the files under `/workspace/assets/`:

- `clip_01.mp4` through `clip_08.mp4` have **38, 39, 40, 35, 40, 37, 35, 35** consecutive frames, respectively. Index them in presentation order starting at **0**. The 10 fps playback rate is not biological time.
- `seeds.json` maps each clip stem to 25 local IDs (`C01` through `C25`). Each value is an interior pixel `[x,y]` in frame 0, not necessarily the centroid. IDs do not correspond across clips.
- `snap_01.png` through `snap_20.png` are shuffled. Assign **one distinct filename** to each clip, including `.png` and no path. Twelve images are unused.

For a clip ending at frame `L`, the target was acquired at `L + Δ`, with **8 ≤ Δ ≤ 14** native time steps. Each field also has either one earlier or later exposure, or one of each. These distractors are 6–10 steps from the target, after `L` but **outside** the target interval. The closest visual match to the last movie frame can be too early. Consider how fast the tissue moves and changes shape and contacts. All images show real tissue, with independent imaging noise. Expect progressive fading, uneven illumination and locally varying focus in the movies. Still exposures can be brighter.

The stage drifts and rotates during a movie. During the gap the stage follows the tissue translationally, holding the final movie axes before reorientation. Each still has its own centered similarity transform. Report the **forward** orientation from those axes to the stored PNG:

1. `mirrored`: integer `1` for a left–right reflection, `0` otherwise.
2. `rotation_deg`: rotate **after** reflection by this angle counterclockwise as viewed on screen. Use a JSON number in `[0,360)`. Error is measured on the circle, with a tolerance of **±2.5° inclusive**.

The zoom factor is in `[0.90,1.10]`. In coordinates relative to the center `(191.5,191.5)`, after reflection the rotation and zoom map `(x,y)` to `scale × (x cos θ + y sin θ, −x sin θ + y cos θ)`. Tissue motion continues throughout. Do not report zoom, translation or gap length.

All images are 384 × 384. Pixel indices `[x,y]` are integers in `0..383`, with origin at top left, x rightwards and y downwards. **Report points in the matched PNG as stored**, not the registered view.

## Cell fates

Each seeded event occurs in the visible movie, at least three frames before its last frame. No seeded event occurs in the gap. Unseeded cells are unrestricted. Give exactly one of these records per seed:

- `survivor`: the original cell persists without dividing. Give one `point` inside its terminal mask.
- `divided`: the mother divides once and both daughters persist through the snapshot. `division_frame` is the first frame with two daughter instances separated by a new junction, not the onset of rounding. Give `daughters`, two terminal points, one in each daughter in either order.
- `extruded`: the apical polygon contracts and disappears permanently from the sheet (a T2 event), at least 20 pixels from every border. Give `extrusion_frame`, the first frame **without** the instance. No point is required.

Event indices are integers in `1..L`. The inclusive tolerances relative to the curated tracks are **±2 frames for division** and **±3 for extrusion**. Points must be inside the correct curated instance masks; unlabeled membrane pixels do not count. Aim well inside each polygon.

## Survivor contact graphs

Use only unordered pairs of **seeded survivors** at both endpoints. Exclude dividing mothers, daughters, extruded cells and unseeded cells. A shared membrane edge counts; a vertex alone or an intervening cell does not.

Let `A` be the set of such contacts in frame 0 and `B` the set in the matched snapshot. Report:

- `final_adjacencies`: `B`, including unchanged edges.
- `lost_adjacencies`: `A` minus `B`.
- `gained_adjacencies`: `B` minus `A`.

A T1 exchange can replace one contact with the other diagonal of a four-cell junction. Report **all net changes**, even if a complementary edge lies outside the survivor set. Do not pair changes or count intermediate reversals.

To exclude ambiguous endpoint pairs, contacts have at least 8 supporting membrane pixels in the curated masks. A supporting pixel is unlabeled and sees exactly the two corresponding nonzero labels in its centered 3 × 3 neighborhood. Noncontacts have at least 6 pixels of Euclidean separation between interior pixel sets. You need not submit masks.

## Submission and scoring

Write one regular, non-symlink UTF-8 JSON file `/workspace/answer.json` of at most 262,144 bytes. Use every clip stem and local ID exactly once. This schematic shows the fields and alternatives; replace placeholders and supply all eight clips and all 200 cells.

```text
{
  "<clip stem>": {
    "snapshot": "snap_<two digits>.png",
    "mirrored": <0 or 1>,
    "rotation_deg": <angle>,
    "cells": {
      "<survivor ID>": {"fate": "survivor", "point": [<x>, <y>]},
      "<mother ID>": {"fate": "divided", "division_frame": <t>, "daughters": [[<x1>, <y1>], [<x2>, <y2>]]},
      "<extruded ID>": {"fate": "extruded", "extrusion_frame": <t>}
    },
    "final_adjacencies": [["<ID a>", "<ID b>"]],
    "lost_adjacencies": [["<ID c>", "<ID d>"]],
    "gained_adjacencies": [["<ID a>", "<ID b>"]]
  }
}
```

Each edge is an array of two distinct survivor IDs. List and endpoint order do not matter. No duplicates, including reversed duplicates within a list. Use `[]` for an empty set. Only `rotation_deg` permits decimal or exponent notation; all other numbers must be JSON integers. No extra or missing fields, duplicate keys, blank or whitespace-padded keys, booleans, nulls or non-finite values.

Reward is **1 only if every match, pose, fate, event time, interior point and edge set is correct within the stated tolerances in every clip; otherwise 0**. Only the JSON file is scored. To keep inspection manageable, use compact crops rather than printing large frame montages.
