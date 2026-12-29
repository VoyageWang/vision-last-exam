# Identify the palynomorphs

You are given 44 anonymous bright-field micrographs of fossil palynomorphs in `/workspace/assets/queries/query_01.jpg` through `query_44.jpg`, and a reference atlas of 20 closely related taxa under `/workspace/assets/reference/`. Each taxon folder `taxon_01` through `taxon_20` contains three independent reference images named `ref_01.jpg`, `ref_02.jpg` and `ref_03.jpg`. Work from the supplied pixels offline; the labels are arbitrary anonymous identifiers, not public catalogue numbers.

The 20 taxa are closely related bisaccate and taeniate/striate palynomorph groups whose outlines, size and stain colour overlap heavily. No per-taxon description is supplied: build your own discrimination between taxa from the three reference images in each folder. Compare micro-morphological structure, for example overall outline; saccus/wing shape, size and attachment; central corpus shape; number, width and direction of taeniae/striae; surface ornament and reticulation; ribs or folds; and germination marks or slits.

Each query is one specimen photographed from a palynological slide. Specimens may be rotated in any orientation, differently focused, vary in stain colour and brightness, be partly broken or torn, and sit beside unrelated debris or dust specks. Ignore the uniform pale background, tiny dust specks and adjacent fragments that do not show the taxon's wall structure. Absolute brightness and colour are not reliable on their own. Query numbers were assigned in random order and carry no label information. The query set is not balanced across taxa (each taxon occurs two or three times); do not assume equal counts.

## Submission and scoring

Write `/workspace/answer.json` as a UTF-8 JSON object with a single key `labels`. Its value is a JSON object whose keys are exactly the 44 query basenames including `.jpg` (`query_01.jpg` through `query_44.jpg`) and whose values are exact taxon labels chosen from `taxon_01` through `taxon_20`. Use the following structure with your own labels:

```json
{"labels": {"query_01.jpg": "<taxon label>", "query_02.jpg": "<taxon label>"}}
```

Use only the exact query basenames as keys; no extra, missing, duplicate or whitespace-padded keys. Values must be exact strings, not numbers or booleans. Use a regular file of at most 65536 bytes. No duplicate JSON keys, no `NaN`/`Infinity` constants, and no trailing text.

The reward is 1 only if every one of the 44 labels matches the expert identification exactly. Any incorrect label, missing key, extra key or malformed submission scores 0. No partial credit.
