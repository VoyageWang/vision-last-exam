#!/usr/bin/env bash
# Annotation-backed regression oracle. No verifier access required.
set -euo pipefail
workspace="${VLE_WORKSPACE_DIR:-/workspace}"
mkdir -p "$workspace"
cat > "$workspace/answer.json" <<'JSON'
{
  "ranking_by_median_3d_clearance": [
    "clip_02",
    "clip_03",
    "clip_04",
    "clip_01"
  ],
  "clips": {
    "clip_01": {
      "median_3d_clearance_mm": 23.537074936632727,
      "min_2d_left_tip_gap_px": 8.0,
      "clearance_3d_at_min_2d_mm": 21.450873563831763,
      "tool_right_jaw_angle_deg": 13.763712396894013,
      "tool_left_jaw_angle_deg": 14.602856005689096
    },
    "clip_02": {
      "median_3d_clearance_mm": 18.779928640243632,
      "min_2d_left_tip_gap_px": 79.2464510246358,
      "clearance_3d_at_min_2d_mm": 18.77987299812103,
      "tool_right_jaw_angle_deg": 34.47449869417772,
      "tool_left_jaw_angle_deg": 35.5836869100796
    },
    "clip_03": {
      "median_3d_clearance_mm": 20.773406172126705,
      "min_2d_left_tip_gap_px": 122.80065146407001,
      "clearance_3d_at_min_2d_mm": 18.99322124986129,
      "tool_right_jaw_angle_deg": 10.56153521151145,
      "tool_left_jaw_angle_deg": 9.39325609055138
    },
    "clip_04": {
      "median_3d_clearance_mm": 21.85211776710184,
      "min_2d_left_tip_gap_px": 123.4382436686459,
      "clearance_3d_at_min_2d_mm": 19.28474262729555,
      "tool_right_jaw_angle_deg": 42.846139295873094,
      "tool_left_jaw_angle_deg": 38.558107290469835
    }
  }
}
JSON
