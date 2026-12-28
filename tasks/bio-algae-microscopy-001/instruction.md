# Read the microalgae fields

Find every microalgal cell in the fifteen complete bright-field microscope fields `/workspace/assets/field_01.png` through `field_15.png`. For each cell, locate its center and assign one species from the six names below. Work from the supplied pixels offline. Fields may be rotated by quarter turns; use the native pixel grid of each delivered image.

Each field is a dense real sample: hundreds of tiny dark dust specks, faint out-of-focus blobs, debris fragments and a pair of gray microfluidic channel edges appear alongside the cells. Do not report debris, dust, channel lines or empty squares. Count cells, not individual internal granules or sub-parts of a cell.

Use `/workspace/assets/atlas.png` as a morphology reference only. Each row shows two independent examples, with the specimen of interest centered. From top to bottom:

- `Platymonas`: medium-large, roughly oval or circular, fairly uniform dense green cell.
- `Chlorella`: small, round, compact green cell; a very small compact green dot is still larger and more structured than dust.
- `Dunaliella salina`: medium, noticeably oval, often elongated, pale olive to yellowish-green with a softer outline.
- `Effrenium`: medium round cell with a warmer golden-brown tint and a darker rim, larger and browner than a pale spot.
- `Porphyridium`: medium round cell with a distinctly reddish or purplish-pink body, sometimes with a darker outer ring.
- `Haematococcus`: the largest cell, broad round to slightly irregular, green to olive-green with many dark internal granules or patches.

The plate is magnified separately. Absolute brightness and color shift between fields; compare shape, relative size, hue balance and internal structure. Several species can coexist in one field. Check the whole image up to its borders.

## Submission and scoring

Write `/workspace/answer.json` as a UTF-8 JSON object. Use all fifteen exact field basenames including `.png` as keys, never the reference plate. Each value is an unordered array of objects with exactly `x`, `y` and `class`. Use `class` as one of the six exact lowercase-or-cased names above (use the exact spelling shown, including spaces and capitals). Use an empty array if a field has no cells. Coordinates are finite JSON numbers, not strings or booleans. No duplicate, extra, missing or whitespace-padded keys. Use a regular file of at most 65536 bytes, numeric tokens of at most 64 characters and decimal exponents after accounting for fractional digits from -100 through 100 inclusive.

Use native PNG pixels as displayed, origin at the top-left pixel center, x rightward and y downward. Require `0 <= x < width` and `0 <= y < height`. Aim for the center of the cell body, not a bright spot or a granule.

The reward is 1 only if **every** field admits a one-to-one matching covering all predictions and all reference cells. Each matched pair must have identical `class` and Euclidean center distance **at most 25 pixels**, inclusive, without rounding. This accommodates slight center ambiguity but is well below the minimum separation between targets. Any miss, extra detection, incorrect class or malformed submission scores 0. No partial credit.
