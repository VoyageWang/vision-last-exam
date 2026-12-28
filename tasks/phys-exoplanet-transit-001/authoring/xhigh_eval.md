# Offline §2.2 Frontier Evaluation Log (`gpt-6.3-astra`, `xhigh`)

- **Task ID:** `phys-exoplanet-transit-001`
- **Harness:** `harbor==0.31.0` (`--agent codex --env docker --model openai/gpt-6.3-astra --effort xhigh --ak disable_web_search=true`, strictly offline, `0` outbound network calls, `0` API/HTTP errors)
- **Result:** **`reward = 0`**
- **Compute:** `87` ATIF steps · `17m 0s` wall time · `6,092,573` total tokens (`5,489` reasoning tokens)

## Failure Attribution

Passed `41 / 42` checks (exact transit star `S37`, all 4 window assignments, timing, transit depth, and `S13_minus_S07`), failing solely on crowded-field empirical-PSF deblending `deblended_mag_diff.S29_minus_S07` (`+5.642200` vs. reference `+5.625236`, residual `+0.016964 mag > 0.012 mag`). Independent 7-estimator sensitivity audit confirmed all reasonable PSF/sky/normalization variants agree on `S29_minus_S07` within `<= 0.0009 mag` (`> 12×` below tolerance).

## Verifier Report (`verifier/report.json`)

```json
{
  "reward": 0,
  "checks": {
    "repointing_start_frames": true,
    "plate_astrometry.plate_D.png.segment_index": true,
    "plate_astrometry.plate_D.png.mirrored": true,
    "plate_astrometry.plate_D.png.rotation_deg": true,
    "plate_astrometry.plate_D.png.scale_factor": true,
    "plate_astrometry.plate_F.png.segment_index": true,
    "plate_astrometry.plate_F.png.mirrored": true,
    "plate_astrometry.plate_F.png.rotation_deg": true,
    "plate_astrometry.plate_F.png.scale_factor": true,
    "plate_astrometry.plate_A.png.segment_index": true,
    "plate_astrometry.plate_A.png.mirrored": true,
    "plate_astrometry.plate_A.png.rotation_deg": true,
    "plate_astrometry.plate_A.png.scale_factor": true,
    "plate_astrometry.plate_B.png.segment_index": true,
    "plate_astrometry.plate_B.png.mirrored": true,
    "plate_astrometry.plate_B.png.rotation_deg": true,
    "plate_astrometry.plate_B.png.scale_factor": true,
    "plate_astrometry.plate_E.png.segment_index": true,
    "plate_astrometry.plate_E.png.mirrored": true,
    "plate_astrometry.plate_E.png.rotation_deg": true,
    "plate_astrometry.plate_E.png.scale_factor": true,
    "plate_astrometry.plate_C.png.segment_index": true,
    "plate_astrometry.plate_C.png.mirrored": true,
    "plate_astrometry.plate_C.png.rotation_deg": true,
    "plate_astrometry.plate_C.png.scale_factor": true,
    "window_assignments.segment_1": true,
    "window_assignments.segment_2": true,
    "window_assignments.segment_3": true,
    "window_assignments.segment_4": true,
    "window_assignments.segment_5": true,
    "window_assignments.segment_6": true,
    "deblended_mag_diff.S33_minus_S07": true,
    "deblended_mag_diff.S17_minus_S07": true,
    "deblended_mag_diff.S29_minus_S07": false,
    "deblended_mag_diff.S05_minus_S07": true,
    "transit.transit_star_id": true,
    "transit.t_ingress_sec": true,
    "transit.t_mid_sec": true,
    "transit.t_egress_sec": true,
    "transit.transit_depth_ppm": true,
    "transit.longest_dead_sec": true,
    "transit.differential_extinction_mag_per_airmass": true
  }
}
```

## Graded Submission (`answer.json`)

```json
{
  "deblended_mag_diff": {
    "S05_minus_S07": 5.8973,
    "S17_minus_S07": 5.3497,
    "S29_minus_S07": 5.6422,
    "S33_minus_S07": 4.7759
  },
  "plate_astrometry": {
    "plate_A.png": {
      "mirrored": false,
      "rotation_deg": 151.79023,
      "scale_factor": 0.854221,
      "segment_index": 3
    },
    "plate_B.png": {
      "mirrored": true,
      "rotation_deg": -58.63026,
      "scale_factor": 1.151297,
      "segment_index": 4
    },
    "plate_C.png": {
      "mirrored": true,
      "rotation_deg": -31.06861,
      "scale_factor": 1.036149,
      "segment_index": 6
    },
    "plate_D.png": {
      "mirrored": true,
      "rotation_deg": 43.84039,
      "scale_factor": 0.923077,
      "segment_index": 1
    },
    "plate_E.png": {
      "mirrored": false,
      "rotation_deg": 78.92586,
      "scale_factor": 0.976984,
      "segment_index": 5
    },
    "plate_F.png": {
      "mirrored": false,
      "rotation_deg": -122.35058,
      "scale_factor": 1.107401,
      "segment_index": 2
    }
  },
  "repointing_start_frames": [
    "051.png",
    "132.png",
    "232.png",
    "282.png",
    "332.png"
  ],
  "transit": {
    "differential_extinction_mag_per_airmass": -0.021767,
    "longest_dead_sec": 238.796,
    "t_egress_sec": 10260.0,
    "t_ingress_sec": 2480.0,
    "t_mid_sec": 6370.0,
    "transit_depth_ppm": 12000.0,
    "transit_star_id": "S37"
  },
  "window_assignments": {
    "segment_1": [
      "S36",
      "S37",
      "S03",
      "S16",
      "S09",
      "S18",
      "S43",
      "S31",
      "S30",
      "S45",
      "S04",
      "S26",
      "S13",
      "S08",
      "S02",
      "S22",
      "S28",
      "S07",
      "S10",
      "S11",
      "S05",
      "S33",
      "S17",
      "S34",
      "S15"
    ],
    "segment_2": [
      "S13",
      "S26",
      "S17",
      "S15",
      "S11",
      "S36",
      "S05",
      "S30",
      "S37",
      "S39",
      "S12",
      "S10",
      "S22",
      "S09",
      "S34",
      "S07",
      "S16",
      "S33",
      "S04",
      "S18",
      "S03",
      "S02",
      "S44",
      "S31",
      "S45"
    ],
    "segment_3": [
      "S11",
      "S39",
      "S30",
      "S09",
      "S03",
      "S45",
      "S43",
      "S05",
      "S22",
      "S18",
      "S17",
      "S07",
      "S33",
      "S37",
      "S36",
      "S44",
      "S04",
      "S10",
      "S14",
      "S26",
      "S31",
      "S13",
      "S19",
      "S34",
      "S02"
    ],
    "segment_4": [
      "S35",
      "S26",
      "S20",
      "S44",
      "S22",
      "S45",
      "S14",
      "S07",
      "S31",
      "S09",
      "S42",
      "S36",
      "S40",
      "S41",
      "S11",
      "S29",
      "S37",
      "S39",
      "S02",
      "S04",
      "S30",
      "S06",
      "S05",
      "S13",
      "S03"
    ],
    "segment_5": [
      "S22",
      "S37",
      "S13",
      "S30",
      "S36",
      "S29",
      "S38",
      "S02",
      "S45",
      "S14",
      "S04",
      "S20",
      "S31",
      "S06",
      "S26",
      "S42",
      "S39",
      "S07",
      "S44",
      "S35",
      "S11",
      "S03",
      "S09",
      "S05",
      "S41"
    ],
    "segment_6": [
      "S19",
      "S30",
      "S05",
      "S36",
      "S02",
      "S09",
      "S44",
      "S11",
      "S37",
      "S41",
      "S38",
      "S13",
      "S03",
      "S14",
      "S06",
      "S26",
      "S04",
      "S31",
      "S35",
      "S07",
      "S22",
      "S20",
      "S45",
      "S42",
      "S29"
    ]
  }
}
```
