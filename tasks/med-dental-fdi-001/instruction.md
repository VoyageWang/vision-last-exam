You are given **34 anonymized clinical dental radiographs** in `/workspace/assets/`:

1. **10 full-arch panoramic dental radiographs (OPGs)**: `/workspace/assets/opg_01.png` through `/workspace/assets/opg_10.png` (each standardized to `2048×1024` 8-bit grayscale, origin `[0, 0]` at the top-left pixel, `x` increasing rightward in `[0, 2048)`, `y` increasing downward in `[0, 1024)`).
   - All 10 panoramic radiographs follow standard clinical panoramic projection (**facing the patient**):
     - **Image-left upper arch** = Patient's maxillary right (**Quadrant 1**, FDI `11` central incisor at upper midline to `18` third molar).
     - **Image-right upper arch** = Patient's maxillary left (**Quadrant 2**, FDI `21` central incisor at upper midline to `28` third molar).
     - **Image-right lower arch** = Patient's mandibular left (**Quadrant 3**, FDI `31` central incisor at lower midline to `38` third molar).
     - **Image-left lower arch** = Patient's mandibular right (**Quadrant 4**, FDI `41` central incisor at lower midline to `48` third molar).
   - Several patients exhibit **extracted missing teeth (edentulous gaps / drifted adjacent molars), retained root stumps, endodontic restorations, and impacted third molars**; assign each tooth its true anatomical permanent FDI slot (`11..18`, `21..28`, `31..38`, `41..48`) rather than naive sequential counting across extraction gaps.

2. **24 shuffled, dihedral-transformed, window-leveled periapical diagnostic target patches**: `/workspace/assets/patch_01.png` through `/workspace/assets/patch_24.png` (each `224×224` 8-bit grayscale).
   - Each `patch_k.png` was extracted as an axis-aligned `224×224` sub-window `W` centered on a single clinically abnormal target tooth `[cx, cy]` (`W = opg[cy - 112 : cy + 112, cx - 112 : cx + 112]`) from one of `opg_01..opg_10`, transformed by one of the **8 dihedral (`D4`) group operations** (`dihedral_from_opg`), and linearly window-leveled in intensity:
     - `"id"`: `W`
     - `"rot90_ccw"`: `np.rot90(W, k=1)` (`90°` counter-clockwise)
     - `"rot180"`: `np.rot90(W, k=2)` (`180°`)
     - `"rot270_ccw"`: `np.rot90(W, k=3)` (`270°` counter-clockwise / `90°` clockwise)
     - `"hflip"`: `np.fliplr(W)` (left-right horizontal mirror flip)
     - `"hflip_rot90_ccw"`: `np.rot90(np.fliplr(W), k=1)` (horizontal flip followed by `90°` CCW rotation)
     - `"hflip_rot180"`: `np.rot90(np.fliplr(W), k=2)` (horizontal flip followed by `180°` rotation, i.e., vertical flip)
     - `"hflip_rot270_ccw"`: `np.rot90(np.fliplr(W), k=3)` (horizontal flip followed by `270°` CCW rotation)

### Task

For every diagnostic target patch (`"patch_01"` through `"patch_24"`), jointly determine:

1. `"opg_id"`: Parent panoramic radiograph ID (`"opg_01"` .. `"opg_10"`).
2. `"dihedral_from_opg"`: Exact dihedral transform (`"id"`, `"rot90_ccw"`, `"rot180"`, `"rot270_ccw"`, `"hflip"`, `"hflip_rot90_ccw"`, `"hflip_rot180"`, or `"hflip_rot270_ccw"`) mapping the `opg_id` sub-window `W` to `patch_k.png`.
3. `"center_xy"`: `[x, y]` pixel coordinates of the patch/target-tooth center in `opg_id` (`2048×1024` frame).
4. `"fdi"`: Exact 2-digit integer FDI tooth number (`11..18`, `21..28`, `31..38`, or `41..48`) of the target abnormal tooth at `center_xy`.
5. `"pathology"`: Primary radiographic diagnosis of that target tooth from the **4 balanced DENTEX clinical classes** (**exactly 6 patches per class across the 24 patches**):
   - `"impacted"`: Unerupted or malpositioned (horizontally / mesioangularly / vertically bone-embedded) impacted tooth failing to reach normal functional occlusion.
   - `"periapical_lesion"`: Well-defined radiolucent periapical bone resorption / granuloma / cyst halo surrounding the root apex (often on endodontically treated or necrotic roots).
   - `"deep_caries"`: Extensive coronal carious radiolucency penetrating deep dentin (`> 2/3` dentin thickness) or breaching directly into the pulp chamber / hollowing the crown, without a primary periapical cyst halo.
   - `"caries"`: Localized coronal enamel or outer/mid-dentin carious radiolucency clearly separated from the pulp chamber by an intact radiopaque dentin bridge and with normal periapical bone.

Write `/workspace/answer.json` with the exact schema below (placeholder values shown):

```json
{
  "patches": {
    "patch_01": {
      "opg_id": "opg_01",
      "dihedral_from_opg": "rot90_ccw",
      "center_xy": [1024.0, 512.0],
      "fdi": 16,
      "pathology": "caries"
    },
    "...": "...",
    "patch_24": {
      "opg_id": "opg_10",
      "dihedral_from_opg": "hflip",
      "center_xy": [1600.0, 640.0],
      "fdi": 38,
      "pathology": "impacted"
    }
  }
}
```

### Grading Rules (`{0, 1}`)

- Top-level JSON object must contain only `"patches"` with exact keys `"patch_01"` .. `"patch_24"` (duplicate or whitespace-colliding keys are rejected).
- For each patch:
  - `"opg_id"` and `"dihedral_from_opg"` must match exactly.
  - `"center_xy"` must lie within **`<= 25.0 px`** Euclidean distance of the ground-truth patch center and inside the clinician-annotated tooth bounding box in `opg_id`.
  - `"fdi"` (integer) and `"pathology"` (string) must match the clinician gold-standard annotation exactly.
- **Reward = 1** if and only if **all 24 / 24** patches pass all five checks simultaneously; otherwise **Reward = 0**.
