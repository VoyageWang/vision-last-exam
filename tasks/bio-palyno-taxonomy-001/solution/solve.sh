#!/usr/bin/env bash
set -euo pipefail
workspace="${VLE_WORKSPACE_DIR:-/workspace}"
mkdir -p "$workspace"
cat <<'EOF' > "$workspace/answer.json"
{
  "labels": {
    "query_01.jpg": "taxon_18",
    "query_02.jpg": "taxon_08",
    "query_03.jpg": "taxon_08",
    "query_04.jpg": "taxon_09",
    "query_05.jpg": "taxon_10",
    "query_06.jpg": "taxon_19",
    "query_07.jpg": "taxon_03",
    "query_08.jpg": "taxon_15",
    "query_09.jpg": "taxon_06",
    "query_10.jpg": "taxon_05",
    "query_11.jpg": "taxon_13",
    "query_12.jpg": "taxon_03",
    "query_13.jpg": "taxon_02",
    "query_14.jpg": "taxon_15",
    "query_15.jpg": "taxon_02",
    "query_16.jpg": "taxon_01",
    "query_17.jpg": "taxon_01",
    "query_18.jpg": "taxon_07",
    "query_19.jpg": "taxon_04",
    "query_20.jpg": "taxon_06",
    "query_21.jpg": "taxon_20",
    "query_22.jpg": "taxon_16",
    "query_23.jpg": "taxon_07",
    "query_24.jpg": "taxon_20",
    "query_25.jpg": "taxon_09",
    "query_26.jpg": "taxon_04",
    "query_27.jpg": "taxon_10",
    "query_28.jpg": "taxon_13",
    "query_29.jpg": "taxon_19",
    "query_30.jpg": "taxon_14",
    "query_31.jpg": "taxon_09",
    "query_32.jpg": "taxon_11",
    "query_33.jpg": "taxon_12",
    "query_34.jpg": "taxon_14",
    "query_35.jpg": "taxon_12",
    "query_36.jpg": "taxon_17",
    "query_37.jpg": "taxon_17",
    "query_38.jpg": "taxon_07",
    "query_39.jpg": "taxon_05",
    "query_40.jpg": "taxon_16",
    "query_41.jpg": "taxon_11",
    "query_42.jpg": "taxon_18",
    "query_43.jpg": "taxon_08",
    "query_44.jpg": "taxon_16"
  }
}
EOF
