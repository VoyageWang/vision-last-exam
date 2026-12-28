# Frontier Offline Self-Evaluation (`geo-satellite-track-001`, v0.3.0)

All runs below were executed strictly offline (`web_search=disabled`) inside Harbor `0.31.0` Docker (`Codex` agent, 4 CPUs, 8192 MiB RAM, `timeout_sec=7200`).

| Version | Model | Reasoning Effort | Trial ID | Runtime | Steps | Reward | Outcome |
|---|---|---|---|---:|---:|---:|---|
| `0.2.0` | `openai/gpt-6.3-astra` | `xhigh` | `geo-satellite-track-001__bLasYjD` | `32m 34s` | `97` | `1.000` | `200/200` fixes (`0` exceptions) |
| `0.3.0` | `openai/gpt-6.3-astra` | `high` | `geo-satellite-track-001__iKyf4yn` | `25m 24s` | — | `1.000` | `360/360` fixes (`0` exceptions) |
| `0.3.0` | `openai/gpt-6.3-astra` | `xhigh` | `geo-satellite-track-001__9wh5kCx` | `51m 21s` | `138` | `1.000` | `360/360` fixes (`0` exceptions) |

## Rationale for Reopening Under Updated `TASK_DESIGN.md §2.2`

Under the updated `TASK_DESIGN.md §2.2` policy (which welcomes high-quality submissions with strong visual bottlenecks for human reviewer evaluation even when a code-executing frontier agent can solve them), we upgraded PR #219 to `v0.3.0` (`10` clips, `60` vehicles, `360` post-cloud fixes, `6` radiometrically inverted open-set survey tiles, and advecting fractal cloud/shadow cover):

- **Superhuman micro-target visual bottleneck**: Tracking 60 sub-10-pixel vehicles across two 11–21 frame full-cloud occlusions per track under time-varying projective camera drift and inverted-contrast open-set maps is infeasible by human inspection and defeats standard CV baselines (raw subtraction `10/360`, raw SIFT `0/360`, polarity-reversed SIFT `28/360`, constant-velocity nearest-neighbor `39/360`, and reviewer `@hongxing-pan`'s independent registration + motion-tracking baseline scored `72/200` on v0.2.0).
- **Strong blind oracle margin & real orbital imagery**: Uses 100% real Jilin-1 orbital satellite video (`Zenodo 24377322`, `CC-BY-4.0`, `20.7 MiB`, `0` YuNet detections across `2,432` dual-scale checks), blind Docker oracle solves `360/360` in `< 24 s` with all max errors `≤ 34%` of inclusive tolerances (`0.745 px` vs `2.2 px`, `0.448 m` path, `1.12°` heading).
