# Offline §2.2 Frontier Evaluation Log (`gpt-6.3-astra`, `xhigh`)

- **Task ID:** `med-oct-volume-001`
- **Harness:** `harbor==0.31.0` (`--agent codex --env docker --model openai/gpt-6.3-astra --effort xhigh --ak disable_web_search=true`, strictly offline, `0` outbound network calls, `0` API/HTTP errors)
- **Result:** **`reward = 0`**
- **Compute:** `377` ATIF steps · `183m 43s` wall time · `41,519,025` total tokens (`54,803` reasoning tokens)

## Evaluation Breakdown (`14` passed / `14` failed / `4` skipped out of `32` checks)

- **Passed (`14`):** `ranking_by_largest_3d_pocket_desc` (`1`); `vol_01`: `has_epiretinal_membrane` (`1`); `vol_02`: `has_epiretinal_membrane`, `has_subretinal_material`, `max_axial_fluid_span_px` (`3`); `vol_03`: `central_slice_has_fluid`, `has_subretinal_material`, `max_axial_fluid_span_px` (`3`); `vol_04`: `central_slice_has_fluid`, `peak_fluid_slice` (`2`); `vol_05`: `central_slice_has_fluid`, `has_epiretinal_membrane`, `has_subretinal_material`, `max_axial_fluid_span_px` (`4`).
- **Failed (`14`):** `ranking_by_total_3d_fluid_desc` (`1`); `vol_01`: `central_slice_has_fluid`, `has_subretinal_material`, `peak_fluid_slice`, `max_axial_fluid_span_px` (`4`); `vol_02`: `central_slice_has_fluid`, `peak_fluid_slice` (`2`); `vol_03`: `has_epiretinal_membrane`, `peak_fluid_slice` (`2`); `vol_04`: `has_epiretinal_membrane`, `has_subretinal_material`, `fluid_point_xy`, `max_axial_fluid_span_px` (`4`); `vol_05`: `peak_fluid_slice` (`1`).
- **Skipped (`4`):** `vol_01.fluid_point_xy`, `vol_02.fluid_point_xy`, `vol_03.fluid_point_xy`, and `vol_05.fluid_point_xy` (skipped by the `elif` branch in `tests/evaluate.py` because `peak_fluid_slice` was outside the `±1` slice tolerance—in fact, submitted slices `vol_01` `z=5` and `vol_02` `z=4` contain `0` reference FLU pixels in `authoring/selection.json`). On the single volume where `peak_fluid_slice` was within tolerance (`vol_04`, `z=9` vs. GT `10`), `fluid_point_xy = [500, 205]` missed the reference fluid mask (`0 / 1` evaluated `fluid_point_xy` checks passed).

## Failure Attribution

The agent produced a schema-valid JSON submission and passed `14` checks (including exact `ranking_by_largest_3d_pocket_desc`, `vol_04.peak_fluid_slice`, and `vol_02/03/05` axial spans), ruling out format or coordinate-system misunderstanding. All `14` failures (and the `4` resulting skipped point checks) come from volumetric OCT micro-perception errors: conflated `ranking_by_total_3d_fluid_desc` (`vol_01` vs. `vol_03`), missed `vol_04.fluid_point_xy` (`[500, 205]` outside fluid mask), overestimated `vol_04.max_axial_fluid_span_px` (`48` vs. `28 px`), underestimated `vol_01.max_axial_fluid_span_px` (`14` vs. `25 px`), misclassified ERM on `vol_03`/`vol_04` and subretinal material on `vol_01`/`vol_04`, false-positived `central_slice_has_fluid` on `vol_01`/`vol_02`, and drifted `> ±1` slice on `peak_fluid_slice` for `vol_01/02/03/05` (picking slices with `0` true fluid voxels on `vol_01` and `vol_02`).

## Verifier Report (`verifier/report.json`)

```json
{
  "reward": 0,
  "failures": [
    "ranking_by_total_3d_fluid_desc",
    "vol_01.central_slice_has_fluid",
    "vol_01.has_subretinal_material",
    "vol_01.peak_fluid_slice",
    "vol_01.max_axial_fluid_span_px",
    "vol_02.central_slice_has_fluid",
    "vol_02.peak_fluid_slice",
    "vol_03.has_epiretinal_membrane",
    "vol_03.peak_fluid_slice",
    "vol_04.has_epiretinal_membrane",
    "vol_04.has_subretinal_material",
    "vol_04.fluid_point_xy",
    "vol_04.max_axial_fluid_span_px",
    "vol_05.peak_fluid_slice"
  ]
}
```

## Graded Submission (`answer.json`)

```json
{
  "ranking_by_largest_3d_pocket_desc": [
    "vol_01",
    "vol_04",
    "vol_03",
    "vol_05",
    "vol_02"
  ],
  "ranking_by_total_3d_fluid_desc": [
    "vol_01",
    "vol_04",
    "vol_03",
    "vol_05",
    "vol_02"
  ],
  "volumes": {
    "vol_01": {
      "central_slice_has_fluid": true,
      "fluid_point_xy": [
        234,
        193
      ],
      "has_epiretinal_membrane": false,
      "has_subretinal_material": false,
      "max_axial_fluid_span_px": 14,
      "peak_fluid_slice": 5
    },
    "vol_02": {
      "central_slice_has_fluid": true,
      "fluid_point_xy": [
        900,
        160
      ],
      "has_epiretinal_membrane": false,
      "has_subretinal_material": false,
      "max_axial_fluid_span_px": 14,
      "peak_fluid_slice": 4
    },
    "vol_03": {
      "central_slice_has_fluid": true,
      "fluid_point_xy": [
        120,
        198
      ],
      "has_epiretinal_membrane": false,
      "has_subretinal_material": false,
      "max_axial_fluid_span_px": 32,
      "peak_fluid_slice": 12
    },
    "vol_04": {
      "central_slice_has_fluid": true,
      "fluid_point_xy": [
        500,
        205
      ],
      "has_epiretinal_membrane": true,
      "has_subretinal_material": false,
      "max_axial_fluid_span_px": 48,
      "peak_fluid_slice": 9
    },
    "vol_05": {
      "central_slice_has_fluid": true,
      "fluid_point_xy": [
        428,
        121
      ],
      "has_epiretinal_membrane": false,
      "has_subretinal_material": true,
      "max_axial_fluid_span_px": 18,
      "peak_fluid_slice": 9
    }
  }
}
```
