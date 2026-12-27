#!/usr/bin/env bash
# Annotation-backed regression oracle. No verifier access required.
set -euo pipefail
workspace="${VLE_WORKSPACE_DIR:-/workspace}"
mkdir -p "$workspace"
cat > "$workspace/answer.json" <<'JSON'
{
  "volumes": {
    "vol_01": {
      "central_slice_has_fluid": false,
      "has_epiretinal_membrane": false,
      "has_subretinal_material": true,
      "peak_fluid_slice": 7,
      "fluid_point_xy": [
        663,
        238
      ],
      "max_axial_fluid_span_px": 25
    },
    "vol_02": {
      "central_slice_has_fluid": false,
      "has_epiretinal_membrane": false,
      "has_subretinal_material": false,
      "peak_fluid_slice": 7,
      "fluid_point_xy": [
        861,
        162
      ],
      "max_axial_fluid_span_px": 14
    },
    "vol_03": {
      "central_slice_has_fluid": true,
      "has_epiretinal_membrane": true,
      "has_subretinal_material": false,
      "peak_fluid_slice": 10,
      "fluid_point_xy": [
        122,
        194
      ],
      "max_axial_fluid_span_px": 27
    },
    "vol_04": {
      "central_slice_has_fluid": true,
      "has_epiretinal_membrane": false,
      "has_subretinal_material": true,
      "peak_fluid_slice": 10,
      "fluid_point_xy": [
        504,
        216
      ],
      "max_axial_fluid_span_px": 28
    },
    "vol_05": {
      "central_slice_has_fluid": true,
      "has_epiretinal_membrane": false,
      "has_subretinal_material": true,
      "peak_fluid_slice": 5,
      "fluid_point_xy": [
        687,
        144
      ],
      "max_axial_fluid_span_px": 16
    }
  },
  "ranking_by_total_3d_fluid_desc": [
    "vol_03",
    "vol_04",
    "vol_01",
    "vol_05",
    "vol_02"
  ],
  "ranking_by_largest_3d_pocket_desc": [
    "vol_01",
    "vol_04",
    "vol_03",
    "vol_05",
    "vol_02"
  ]
}
JSON
