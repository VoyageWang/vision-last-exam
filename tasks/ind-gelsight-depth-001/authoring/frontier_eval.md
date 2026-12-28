# Frontier Offline Self-Evaluation (`ind-gelsight-depth-001`, v0.2.0)

Both runs below were executed strictly offline (`web_search=disabled`) inside Harbor `0.31.0` Docker (`Codex` agent, 4 CPUs, 8192 MiB RAM, `timeout_sec=7200`).

| Model | Reasoning Effort | Trial ID | Runtime | Steps | Tokens | Reward | Outcome |
|---|---|---|---:|---:|---:|---:|---|
| `openai/gpt-6.3-astra` | `high` | `ind-gelsight-depth-001__dCEX53K` | `23m 04s` | `61` | `3,917,788` | **`0.000`** | **`20/24`** passed (`4/24` failed both X & Y by `0.476 / 0.294 mm`) |
| `openai/gpt-6.3-astra` | `xhigh` | `ind-gelsight-depth-001__Sc6JEfL` | `29m 03s` | — | — | `1.000` | `24/24` passed (`0` exceptions) |

## Failure Breakdown at `effort=high` (`dCEX53K`, `reward = 0.000`)

Complete, schema-valid `/workspace/answer.json` produced with `0` exceptions and `0` outbound network calls. While the 16-contact `x_mm` ranking passed, four severe boundary/out-of-FOV grazing contacts failed both bench axes (`|Δx| = 0.4755 mm`, `|Δy| = 0.2939 mm`, radial error `0.559 mm` vs `0.22 mm` inclusive per-axis limit):

- `probe_06`: GT `(1.9859, 7.5522)` vs pred `(1.5104, 7.8461)` (`dx = -0.4755`, `dy = +0.2939`)
- `probe_08`: GT `(1.2977, 7.7147)` vs pred `(0.8222, 8.0085)` (`dx = -0.4755`, `dy = +0.2939`)
- `probe_17`: GT `(1.7230, 7.9775)` vs pred `(1.2475, 8.2714)` (`dx = -0.4755`, `dy = +0.2939`)
- `probe_18`: GT `(1.7850, 9.7793)` vs pred `(1.3095, 10.0731)` (`dx = -0.4755`, `dy = +0.2939`)

By contrast, the blind photometric-stereo reference solver (`solution/solve.sh`, `2.60 s` on 4 CPUs) passes `24/24` with max absolute errors `0.09840 mm` (X) and `0.10346 mm` (Y) — under half the `0.22 mm` tolerance.
