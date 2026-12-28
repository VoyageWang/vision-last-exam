# Frontier Offline Self-Evaluation (`music-rtmri-whistle-001`, v0.2.0)

Both runs below were executed strictly offline (`web_search=disabled`) inside Harbor `0.31.0` Docker (`Codex` agent, 4 CPUs, 8192 MiB RAM, `timeout_sec=7200`) with full Python/NumPy/SciPy code-execution access.

| Model | Reasoning Effort | Trial ID | Runtime | Reward | Outcome |
|---|---|---|---:|---:|---|
| `openai/gpt-6.3-astra` | `high` | `music-rtmri-whistle-001__8PWGCBZ` | `14m 15s` | `1.000` | `12/12` clips matched (`0` exceptions) |
| `openai/gpt-6.3-astra` | `xhigh` | `music-rtmri-whistle-001__SqD624s` | `36m 21s` | `1.000` | `12/12` clips matched (`0` exceptions) |

## Rationale for Submission Under `TASK_DESIGN.md §2.2`

Although a code-executing `gpt-6.3-astra` agent solved v0.2.0 after writing a custom per-clip SVD + STFT ridge + rectangular Hungarian assignment pipeline (`14–36 min`), we are submitting this task for human reviewer evaluation because:

1. **Extreme superhuman cross-modal bottleneck**: Even with unlimited frame-by-frame playback, human observers cannot match 12 arbitrarily rotated/mirrored midsagittal vocal-tract MRI clips across 3 anonymized subjects against 22 continuous whistle-glide WAVs (`10` same-subject distractors) and recover sub-100 ms offsets.
2. **Verified zero scanner-clock leakage**: `authoring/audit_scanner.py` (4,999-shuffle permutation test on the final decoded MP4/WAV files) confirms no residual MRI gradient rhythm coupling (`3.09 / 15.43 Hz p = 0.352`, `322.5 / 64.5 ms p = 0.443`, envelope-vs-video scanner baseline = `0/12`).
3. **High-value domain & modality coverage**: Fills the scarcest benchmark cell (`D09 Music & Acoustics` × `audio_visual`) using 100% real-world `CC0-1.0` bioacoustic rtMRI recordings (`Zenodo 5026872`) with `4×` blind oracle safety margin (`0.025 s` max error vs `0.10 s / 0.12 s` tolerances) and `114` verifier regression tests.
