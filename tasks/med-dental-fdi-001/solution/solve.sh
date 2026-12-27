#!/usr/bin/env bash
set -euo pipefail
workspace="${VLE_WORKSPACE_DIR:-/workspace}"
mkdir -p "$workspace"
cat <<'EOF' > "$workspace/answer.json"
{
  "patches": {
    "patch_01": {
      "opg_id": "opg_08",
      "dihedral_from_opg": "hflip_rot180",
      "center_xy": [
        1499.0,
        497.0
      ],
      "fdi": 26,
      "pathology": "caries"
    },
    "patch_02": {
      "opg_id": "opg_07",
      "dihedral_from_opg": "rot180",
      "center_xy": [
        483.0,
        619.0
      ],
      "fdi": 48,
      "pathology": "impacted"
    },
    "patch_03": {
      "opg_id": "opg_06",
      "dihedral_from_opg": "rot90_ccw",
      "center_xy": [
        1722.0,
        472.0
      ],
      "fdi": 28,
      "pathology": "deep_caries"
    },
    "patch_04": {
      "opg_id": "opg_02",
      "dihedral_from_opg": "hflip",
      "center_xy": [
        1789.0,
        545.0
      ],
      "fdi": 38,
      "pathology": "impacted"
    },
    "patch_05": {
      "opg_id": "opg_09",
      "dihedral_from_opg": "rot90_ccw",
      "center_xy": [
        1423.0,
        669.0
      ],
      "fdi": 36,
      "pathology": "deep_caries"
    },
    "patch_06": {
      "opg_id": "opg_09",
      "dihedral_from_opg": "rot270_ccw",
      "center_xy": [
        648.0,
        482.0
      ],
      "fdi": 16,
      "pathology": "deep_caries"
    },
    "patch_07": {
      "opg_id": "opg_06",
      "dihedral_from_opg": "hflip",
      "center_xy": [
        886.0,
        713.0
      ],
      "fdi": 44,
      "pathology": "periapical_lesion"
    },
    "patch_08": {
      "opg_id": "opg_02",
      "dihedral_from_opg": "hflip_rot180",
      "center_xy": [
        569.0,
        667.0
      ],
      "fdi": 46,
      "pathology": "caries"
    },
    "patch_09": {
      "opg_id": "opg_04",
      "dihedral_from_opg": "hflip",
      "center_xy": [
        831.0,
        423.0
      ],
      "fdi": 15,
      "pathology": "periapical_lesion"
    },
    "patch_10": {
      "opg_id": "opg_10",
      "dihedral_from_opg": "rot90_ccw",
      "center_xy": [
        463.0,
        620.0
      ],
      "fdi": 47,
      "pathology": "deep_caries"
    },
    "patch_11": {
      "opg_id": "opg_02",
      "dihedral_from_opg": "id",
      "center_xy": [
        439.0,
        406.0
      ],
      "fdi": 18,
      "pathology": "deep_caries"
    },
    "patch_12": {
      "opg_id": "opg_08",
      "dihedral_from_opg": "id",
      "center_xy": [
        1440.0,
        696.0
      ],
      "fdi": 36,
      "pathology": "caries"
    },
    "patch_13": {
      "opg_id": "opg_03",
      "dihedral_from_opg": "rot270_ccw",
      "center_xy": [
        1034.0,
        763.0
      ],
      "fdi": 31,
      "pathology": "periapical_lesion"
    },
    "patch_14": {
      "opg_id": "opg_04",
      "dihedral_from_opg": "hflip_rot270_ccw",
      "center_xy": [
        1623.0,
        651.0
      ],
      "fdi": 38,
      "pathology": "impacted"
    },
    "patch_15": {
      "opg_id": "opg_01",
      "dihedral_from_opg": "hflip_rot270_ccw",
      "center_xy": [
        468.0,
        398.0
      ],
      "fdi": 18,
      "pathology": "impacted"
    },
    "patch_16": {
      "opg_id": "opg_04",
      "dihedral_from_opg": "rot270_ccw",
      "center_xy": [
        613.0,
        660.0
      ],
      "fdi": 47,
      "pathology": "deep_caries"
    },
    "patch_17": {
      "opg_id": "opg_06",
      "dihedral_from_opg": "id",
      "center_xy": [
        720.0,
        723.0
      ],
      "fdi": 46,
      "pathology": "periapical_lesion"
    },
    "patch_18": {
      "opg_id": "opg_10",
      "dihedral_from_opg": "hflip_rot270_ccw",
      "center_xy": [
        1578.0,
        656.0
      ],
      "fdi": 37,
      "pathology": "periapical_lesion"
    },
    "patch_19": {
      "opg_id": "opg_05",
      "dihedral_from_opg": "rot180",
      "center_xy": [
        700.0,
        638.0
      ],
      "fdi": 47,
      "pathology": "caries"
    },
    "patch_20": {
      "opg_id": "opg_07",
      "dihedral_from_opg": "hflip_rot90_ccw",
      "center_xy": [
        1211.0,
        788.0
      ],
      "fdi": 34,
      "pathology": "periapical_lesion"
    },
    "patch_21": {
      "opg_id": "opg_02",
      "dihedral_from_opg": "hflip_rot90_ccw",
      "center_xy": [
        641.0,
        436.0
      ],
      "fdi": 16,
      "pathology": "caries"
    },
    "patch_22": {
      "opg_id": "opg_10",
      "dihedral_from_opg": "hflip_rot180",
      "center_xy": [
        332.0,
        603.0
      ],
      "fdi": 48,
      "pathology": "impacted"
    },
    "patch_23": {
      "opg_id": "opg_10",
      "dihedral_from_opg": "rot180",
      "center_xy": [
        1637.0,
        293.0
      ],
      "fdi": 28,
      "pathology": "impacted"
    },
    "patch_24": {
      "opg_id": "opg_04",
      "dihedral_from_opg": "hflip_rot90_ccw",
      "center_xy": [
        1410.0,
        467.0
      ],
      "fdi": 26,
      "pathology": "caries"
    }
  }
}
EOF
