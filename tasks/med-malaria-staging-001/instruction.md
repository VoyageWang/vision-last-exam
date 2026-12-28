# Read the thin blood films

Find every malaria-infected erythrocyte in the twelve complete microscope fields `/workspace/assets/smear_01.png` through `smear_12.png`. For each infected cell, locate its center and assign one developmental stage. Work from the supplied pixels offline. Fields may be negative. Count cells, not individual chromatin dots, pigment grains or daughter forms. Do not report platelets, stain precipitate, white cells or uninfected red cells.

Use `/workspace/assets/atlas.png` as a morphology reference only. Each row shows two independent examples, with the specimen of interest centered. From top to bottom:

- `ring`: a small delicate loop or fine rim, often just a compact chromatin dot with a faint arc in an otherwise intact cell. This class includes early ring-form trophozoites.
- `trophozoite`: larger, commonly irregular or amoeboid cytoplasm, sometimes with a broad vacuole and clustered dark pigment, without a field of separate daughter forms.
- `schizont`: multiple distinct, repeated chromatin-bearing bodies grouped within a single cell. Distinguish them from a few irregular pigment granules.
- `gametocyte`: in these fields look for a single elongated, often curved body with concentrated pigment rather than repeated daughter forms.

The plate is magnified separately. Scale, rotation, staining and contrast vary; compare structure, not absolute color. A platelet can have a dark dot but usually lacks the surrounding red cell and fine cytoplasmic rim. A leukocyte can have a large connected lobulated nucleus. Different stages can coexist in one field. Check touching cells separately, including small peripheral rings, and inspect the whole image up to its borders.

## Submission and scoring

Write `/workspace/answer.json` as a UTF-8 JSON object. Use all twelve exact smear basenames including `.png` as keys, never the reference plate. Each value is an unordered array of objects with exactly `x`, `y` and `stage`. Use an empty array for a negative field. Coordinates are finite JSON numbers, not strings or booleans. `stage` is exactly one of the four lowercase names above. No duplicate, extra, missing or whitespace-padded keys. Use a regular file of at most 65536 bytes, numeric tokens of at most 64 characters and decimal exponents after accounting for fractional digits from -100 through 100 inclusive.

Use native PNG pixels as displayed, origin at the top-left pixel center, x rightward and y downward. Require `0 <= x < width` and `0 <= y < height`. Aim for the center of the bounding rectangle of the infected red cell, not a peripheral dot. For a poorly defined or distorted host use the center of the visible infected cell body, including the full crescent for elongated forms.

The reward is 1 only if **every** field admits a one-to-one matching covering all predictions and all reference cells. Each matched pair must have identical stage and Euclidean center distance **at most 30 pixels**, inclusive, without rounding. This accommodates irregular outlines and off-center inclusions but is smaller than a typical red-cell radius. Any miss, extra detection, incorrect stage or malformed submission scores 0. No partial credit.
