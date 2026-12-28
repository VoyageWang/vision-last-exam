# Offline §2.2 Frontier Evaluation Log (`gpt-6.3-astra`, `xhigh`)

- **Task ID:** `music-spatial-doa-001`
- **Harness:** `harbor==0.31.0` (`--agent codex --env docker --model openai/gpt-6.3-astra --effort xhigh --ak disable_web_search=true`, strictly offline, `0` outbound network calls, `0` API/HTTP errors)
- **Result:** **`reward = 0`**
- **Compute:** `160` ATIF steps · `86m 27s` wall time · `19,195,146` total tokens (`18,663` reasoning tokens)

## Failure Attribution

Solved all visual/pairing scaffolding (`10 / 10` WAV pairings, `room_id`, `video_hflipped`, panoramic crops `<= 2.0 px`, scale factors `<= 0.0027`, bell onsets `<= 0.10 s`, and bell DOAs `<= 9.39°`), yet passed only `1 / 10` full recordings (`video_05.mp4`) and `1 / 2` room `SO(3)` matrices (`room_1` rotation error `8.36° > 5.5°`; `7 / 10` asynchronous audio offsets failed up to `0.496 s > 0.08 s`; `7 / 10` concurrent off-screen fan 3D DOAs failed by `10.95°–13.60° > 10.0°`).

## Verifier Report (`verifier/report.json`)

```json
{
  "reward": 0,
  "rooms": {
    "room_1": {
      "orthogonality_error": 1.2552080204090337e-09,
      "determinant": 0.9999999996432739,
      "rotation_error_deg": 8.362904171645418,
      "passed": false
    },
    "room_2": {
      "orthogonality_error": 1.5501003296309055e-09,
      "determinant": 1.0000000000511788,
      "rotation_error_deg": 4.23508079551224,
      "passed": true
    }
  },
  "videos": {
    "video_01.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        1.400000000000091,
        1.5
      ],
      "scale_error": 8.999999999992347e-05,
      "offset_error_sec": 0.49617884551217595,
      "onset_error_sec": 0.0,
      "angular_error_deg": {
        "bell": 4.6874800051420555,
        "fan": 11.424394119161477
      },
      "passed": false
    },
    "video_02.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        2.0,
        0.0
      ],
      "scale_error": 7.000000000090267e-06,
      "offset_error_sec": 0.33453186519853095,
      "onset_error_sec": 0.09999999999999987,
      "angular_error_deg": {
        "bell": 5.752414725935316,
        "fan": 13.42757945719208
      },
      "passed": false
    },
    "video_03.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        1.0,
        1.0
      ],
      "scale_error": 0.0013090000000000046,
      "offset_error_sec": 0.10339673006339767,
      "onset_error_sec": 0.0,
      "angular_error_deg": {
        "bell": 4.6874800051420555,
        "fan": 11.701062732517263
      },
      "passed": false
    },
    "video_04.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        2.0,
        0.0
      ],
      "scale_error": 0.0010689999999999866,
      "offset_error_sec": 0.08968668668668545,
      "onset_error_sec": 0.0,
      "angular_error_deg": {
        "bell": 5.833947086323778,
        "fan": 13.427579457192081
      },
      "passed": false
    },
    "video_05.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        0.6000000000000227,
        0.7000000000000455
      ],
      "scale_error": 0.0008899999999999464,
      "offset_error_sec": 0.03127327327328144,
      "onset_error_sec": 0.0,
      "angular_error_deg": {
        "bell": 7.888014976188607,
        "fan": 5.070532759982336
      },
      "passed": true
    },
    "video_06.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        1.0,
        0.0
      ],
      "scale_error": 0.0013699999999999823,
      "offset_error_sec": 0.05617450784117484,
      "onset_error_sec": 0.0,
      "angular_error_deg": {
        "bell": 4.6874800051420555,
        "fan": 10.95211041191052
      },
      "passed": false
    },
    "video_07.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        1.0,
        0.0
      ],
      "scale_error": 0.00017000000000000348,
      "offset_error_sec": 0.16938405071738782,
      "onset_error_sec": 0.09999999999999987,
      "angular_error_deg": {
        "bell": 9.390523695843294,
        "fan": 7.880250441217933
      },
      "passed": false
    },
    "video_08.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        1.0,
        2.0
      ],
      "scale_error": 0.002729999999999899,
      "offset_error_sec": 0.047477477477478325,
      "onset_error_sec": 0.10000000000000009,
      "angular_error_deg": {
        "bell": 4.573188532512519,
        "fan": 11.108275538254901
      },
      "passed": false
    },
    "video_09.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        1.0,
        0.0
      ],
      "scale_error": 0.00030999999999992145,
      "offset_error_sec": 0.10340940940941024,
      "onset_error_sec": 0.10000000000000009,
      "angular_error_deg": {
        "bell": 9.390523695843289,
        "fan": 8.094624097790291
      },
      "passed": false
    },
    "video_10.mp4": {
      "correct": {
        "audio": true,
        "room_id": true,
        "video_hflipped": true
      },
      "crop_error_px": [
        2.0,
        0.0
      ],
      "scale_error": 0.0006829999999999892,
      "offset_error_sec": 0.31771604938271647,
      "onset_error_sec": 0.09999999999999998,
      "angular_error_deg": {
        "bell": 5.726964154597423,
        "fan": 13.59619119329375
      },
      "passed": false
    }
  }
}
```

## Graded Submission (`answer.json`)

```json
{
  "room_mic_rotation_matrix": {
    "room_1": [
      [
        -0.419288792,
        0.858274497,
        -0.295908426
      ],
      [
        -0.840963216,
        -0.244391213,
        0.482756465
      ],
      [
        0.342020143,
        0.451262477,
        0.824247777
      ]
    ],
    "room_2": [
      [
        -0.121996513,
        0.87945919,
        -0.460074325
      ],
      [
        -0.939321117,
        0.04743107,
        0.339744216
      ],
      [
        0.320612991,
        0.473605139,
        0.820308163
      ]
    ]
  },
  "videos": {
    "video_01.mp4": {
      "audio": "audio_03.wav",
      "audio_offset_sec": 0.884,
      "bell": {
        "azimuth_deg": -76,
        "elevation_deg": -31
      },
      "bell_onset_sec": 1.2,
      "crop_x0": 1174.6,
      "crop_y0": 626.5,
      "fan": {
        "azimuth_deg": 17,
        "elevation_deg": -26.5
      },
      "room_id": "room_1",
      "scale_factor": 1.1835,
      "video_hflipped": true
    },
    "video_02.mp4": {
      "audio": "audio_04.wav",
      "audio_offset_sec": 0.736,
      "bell": {
        "azimuth_deg": -48,
        "elevation_deg": -23
      },
      "bell_onset_sec": 1.8,
      "crop_x0": 1021,
      "crop_y0": 592,
      "fan": {
        "azimuth_deg": 28,
        "elevation_deg": -25.5
      },
      "room_id": "room_1",
      "scale_factor": 1.174,
      "video_hflipped": false
    },
    "video_03.mp4": {
      "audio": "audio_10.wav",
      "audio_offset_sec": 0.86,
      "bell": {
        "azimuth_deg": -76,
        "elevation_deg": -31
      },
      "bell_onset_sec": 3.4,
      "crop_x0": 1150,
      "crop_y0": 629,
      "fan": {
        "azimuth_deg": 17,
        "elevation_deg": -26.5
      },
      "room_id": "room_1",
      "scale_factor": 1.047,
      "video_hflipped": false
    },
    "video_04.mp4": {
      "audio": "audio_14.wav",
      "audio_offset_sec": 1.203,
      "bell": {
        "azimuth_deg": -48,
        "elevation_deg": -23
      },
      "bell_onset_sec": 3.3,
      "crop_x0": 1031,
      "crop_y0": 594,
      "fan": {
        "azimuth_deg": 28,
        "elevation_deg": -25.5
      },
      "room_id": "room_1",
      "scale_factor": 0.925,
      "video_hflipped": true
    },
    "video_05.mp4": {
      "audio": "audio_11.wav",
      "audio_offset_sec": 1.142,
      "bell": {
        "azimuth_deg": -36,
        "elevation_deg": -21
      },
      "bell_onset_sec": 3.1,
      "crop_x0": 977.6,
      "crop_y0": 563.7,
      "fan": {
        "azimuth_deg": -96,
        "elevation_deg": -30
      },
      "room_id": "room_2",
      "scale_factor": 0.9095,
      "video_hflipped": false
    },
    "video_06.mp4": {
      "audio": "audio_01.wav",
      "audio_offset_sec": 1.085,
      "bell": {
        "azimuth_deg": -76,
        "elevation_deg": -31
      },
      "bell_onset_sec": 2.7,
      "crop_x0": 1162,
      "crop_y0": 586,
      "fan": {
        "azimuth_deg": 17,
        "elevation_deg": -26.5
      },
      "room_id": "room_1",
      "scale_factor": 0.934,
      "video_hflipped": false
    },
    "video_07.mp4": {
      "audio": "audio_15.wav",
      "audio_offset_sec": 0.248,
      "bell": {
        "azimuth_deg": 29,
        "elevation_deg": -22
      },
      "bell_onset_sec": 1.1,
      "crop_x0": 781,
      "crop_y0": 581,
      "fan": {
        "azimuth_deg": 68,
        "elevation_deg": -22
      },
      "room_id": "room_2",
      "scale_factor": 0.903,
      "video_hflipped": true
    },
    "video_08.mp4": {
      "audio": "audio_08.wav",
      "audio_offset_sec": 0.57,
      "bell": {
        "azimuth_deg": -76,
        "elevation_deg": -31
      },
      "bell_onset_sec": 2.4,
      "crop_x0": 642,
      "crop_y0": 576,
      "fan": {
        "azimuth_deg": 17,
        "elevation_deg": -26.5
      },
      "room_id": "room_1",
      "scale_factor": 0.81,
      "video_hflipped": false
    },
    "video_09.mp4": {
      "audio": "audio_16.wav",
      "audio_offset_sec": 1.106,
      "bell": {
        "azimuth_deg": 29,
        "elevation_deg": -22
      },
      "bell_onset_sec": 2.4,
      "crop_x0": 776,
      "crop_y0": 576,
      "fan": {
        "azimuth_deg": 68,
        "elevation_deg": -22
      },
      "room_id": "room_2",
      "scale_factor": 0.839,
      "video_hflipped": true
    },
    "video_10.mp4": {
      "audio": "audio_12.wav",
      "audio_offset_sec": 0.835,
      "bell": {
        "azimuth_deg": -48,
        "elevation_deg": -23
      },
      "bell_onset_sec": 0.9,
      "crop_x0": 1015,
      "crop_y0": 591,
      "fan": {
        "azimuth_deg": 28,
        "elevation_deg": -25.5
      },
      "room_id": "room_1",
      "scale_factor": 1.2565,
      "video_hflipped": true
    }
  }
}
```
