# Three-block coseismic radar survey

Recover the earthquake displacement at four stations in each of eight surveys. The observations are controlled re-observations of measured Sentinel-1 deformation fields. Different regional sub-swaths form the three sides of each simulated branching rupture; the synthetic relief, satellite geometries and phase errors are survey-specific. Do not assume that displacement is continuous between blocks or that views from different surveys have the same datum.

## Anonymous observations

`/workspace/assets/survey.json` lists `sites` for `scene_01` through `scene_08` and `tiles` with sensor directions for all 30 images. Every primary scene is an ascending C-band observation. Find its two matching views in the open pool `pass_01` through `pass_22`: one descending C-band pass and one S- or L-band pass. Both longer bands occur. Use each pass at most once; six passes have no primary mate. The secondary band labels are unknown. Wavelengths in mm are **C = 55.46576, S = 96.400, L = 236.057**.

All rasters are 384 × 384 unsigned 16-bit grayscale PNGs. Decode an integer sample `p` as follows:

* `<ID>_phase.png`: `2π((p+0.5)/65536 − 0.5)` radians.
* `<ID>_quality.png`: `Q = p/65535`. The quality proxy contains shared terrain structure but also view-specific multiplicative speckle and shadows. It is neither displacement nor elevation.
* `<scene ID>_dem.png`: height `H = 2.4 p/65535` km in the **primary** frame. There is one DEM per primary, not per pass.

Each tile has a branching band with `Q ≤ 0.04` and independent uniform phase, separating three coherent blocks. Outside that band the phase is noisy even at usable quality: the local standard deviation is about 0.42–0.90 rad. There are phase residues inside the blocks and locally dense fringes. Phase differences along a path across the band have no physical meaning.

## Geometry

Use zero-based pixel centers `[x,y] = [column,row]` with right and down positive. For secondary coordinates `s`, the corresponding primary point is

```
o = [191.5,191.5]ᵀ
p = o + A (s − o) + t
```

Report `matrix` as the two rows of the real invertible 2×2 matrix `A`, and `shift` as `[tx,ty]` in primary pixels. This is a full affine map, not necessarily orientation-preserving. It includes rotation, possible reflection and anisotropic foreshortening. Singular values lie in [0.78,1.22]; each shift component is in [−10,10]. Use only overlapping support; image edges are not periodic. The surveyed windows lie inside all three footprints.

`tiles[ID].look = [hx,hy,hup]` is a unit vector pointing toward the sensor in the tile's orthonormal horizontal display axes and physical up. The horizontal basis change is the orthogonal polar factor `R = A (AᵀA)^(−1/2)` using the positive-definite square root. Keep a reflection if present. **Do not apply stretch, shear or translation to a direction.** For the primary use identity geometry. With `east = sites[scene].east` the horizontal unit vector for physical east in the primary frame, eastward and upward motion `E,U` in mm, and north motion zero, the signed line-of-sight (LOS) displacement toward the sensor is

`d = dot(R [hx,hy]ᵀ, east) E + hup U`.

## Phase, atmosphere and stations

At a tile pixel `[x,y]` mapping to primary position `p`, the coherent observation is

```
wrap(4π d(p)/λ + c0 + c1 x + c2 y + c3 x² + c4 x y + c5 y² + κ H(p) + noise)
```

Here `wrap` maps to `[−π,π)`, `λ` is the tile wavelength in mm, and the quadratic is in the tile's **native** pixel coordinates. Each tile has its own unknown six coefficients and its own signed stratified delay coefficient `κ` in [−9.5,9.5] rad/km. The delay spans about three to four turns over the relief. Use bilinear sampling of the DEM on the common footprint. The nuisance surface is shared by all three blocks **within** a tile. Report `κ` with the sign in this forward model, not the sign of the correction.

Coordinates in `sites` are primary-frame pixel centers. Each of the ten `references` is a stabilized footwall benchmark: `E = U = 0` throughout the disk of radius 12 primary pixels around its center. The four `targets` are **11 × 11 squares** (offsets −5 through +5 inclusive in both axes). The first two lie on one detached block and the last two on the other. Each detached block has its own independent whole-phase ambiguity in each view. All three matched views measure the same E and U on their overlap, apart from noise, sampling and nuisance terms.

Independent survey limits on the **window means** are `|E| ≤ 140 mm`, `−290 ≤ U ≤ 55 mm` and `sqrt(E² + U²) < 300 mm`. These are physical constraints, not extra grading tolerances. Do not independently zero the detached blocks. Use the arithmetic spatial means of the underlying deformation in the specified primary squares, not circular means of wrapped samples.

## Deliverable

Write `/workspace/answer.json` with the following structure, expanding the repetitions and replacing placeholders:

```text
{
  "scenes": {
    "<scene ID>": {
      "passes": [
        {"id": "<pass ID>", "band": "C", "matrix": [[<a>,<b>],[<c>,<d>]], "shift": [<tx>,<ty>]},
        {"id": "<pass ID>", "band": "<S or L>", "matrix": [[<a>,<b>],[<c>,<d>]], "shift": [<tx>,<ty>]}
      ],
      "tropo_rad_per_km": [<number>,<number>,<number>],
      "targets": [
        {"cycles": [<integer>,<integer>,<integer>],
         "rad": [<number>,<number>,<number>],
         "los_mm": [<number>,<number>,<number>],
         "east_mm": <number>, "up_mm": <number>},
        ... four target objects in listed order ...
      ]
    },
    ... eight scenes in total ...
  },
  "order": [<eight ranked scene ID strings>]
}
```

The pass order is **[descending C, longer band]**. Every three-element array is in **[primary C, descending C, longer band]** order. `tropo_rad_per_km` gives the three κ values. For each target, `east_mm` and `up_mm` give mean E and U, `los_mm` gives the three signed mean d values, `rad` gives their deformation-only phases `Φ = 4π d / λ`, and `cycles` gives `floor(Φ/(2π) + 0.5)` for each mean, not an algorithm's internal integer adjustments. Rank scenes by **increasing minimum `up_mm` over the four targets**, largest subsidence first. The correct ordering is strict; do not round before sorting.

**Binary scoring.** All pass IDs, band labels, cycle counts and the entire order must be exact. Inclusive absolute tolerances per scalar: **0.006** per matrix entry, **1 pixel** per shift component, **0.35 rad/km** per κ, **1.5 rad** per phase, **6.5 mm** per LOS and **8 mm** per east or up value. Submit a regular non-symlink UTF-8 JSON file of at most 131072 bytes. Use exactly the keys, types and lengths shown, finite JSON numbers for continuous fields, and integer literals without fractions or exponents for cycles. No booleans, nulls, extra, duplicate, empty or whitespace-padded keys. Object key order is immaterial.
