# Handwriting attribution with unused references

The reference collection in `/workspace/assets/` contains natural handwriting from 28 different writers. Only 16 of them also supplied questioned specimens. Identify the writer of each questioned specimen using only the images provided. Do not retrieve source documents or use external lookup.

- `natural_01.png` through `natural_28.png`: one upright reference per writer.
- `blockcaps_01.png` through `blockcaps_16.png`: one block-capital specimen per selected writer.
- `disguised_01.png` through `disguised_16.png`: one specimen from each of the **same 16 writers**, who were asked to change their usual handwriting style.

All three groups are independently numbered. The writers copied standardized Western Latin-script reference passages. Text differs between conditions. Each 768 × 512 binary image contains four interior line fragments. The pages underwent small independent scan rotations and uniform changes of scale before the fragments were cropped and re-spaced. Words and strokes can be cut off. A questioned scan may be upright or rotated by 180° as a whole, in addition to the small scan perturbation. Do not report scan orientation.

## Deliverable

Write one UTF-8 JSON object (at most 64 KiB) to `/workspace/answer.json` with exactly the following two mappings. The example uses fictitious placeholders and omits entries:

```json
{
  "blockcaps_to_natural": {"blockcaps_XX": "natural_YY"},
  "disguised_to_natural": {"disguised_ZZ": "natural_YY"}
}
```

Use exact, case-sensitive filename stems without extensions. Each mapping must include every ID of its questioned group exactly once, and map to 16 **distinct** natural IDs. The two sets of 16 natural IDs must be identical, leaving 12 references unused. Do not include additional fields, duplicate keys or explanations.

Reward is 1 only for all 32 correct links; otherwise it is 0.
