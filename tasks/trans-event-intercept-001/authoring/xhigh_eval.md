# Frontier Offline Baseline Evaluation (`gpt-6.3-astra`, `effort=xhigh`)

## Run Configuration

- **Model**: `openai/gpt-6.3-astra`
- **Reasoning effort**: `xhigh`
- **Web search**: `disabled` (offline)
- **Harness**: Harbor `0.31.0` (Codex agent, Docker, 4 CPUs, 8192 MiB RAM, `timeout_sec = 7200`)
- **Trial ID**: `trans-event-intercept-001__ELrS4TC`
- **Task Version**: `0.2.0`

## Outcome

- **Binary reward**: **`0.000`**
- **Runtime**: `54m 33s` (`0` exceptions, `0` outbound network calls)
- **Usage**: `148` steps, `10,593,098` total tokens (`10,554,782` prompt / `38,316` completion / `11,714` reasoning output tokens)
- **Graded submission**: Complete, schema-valid `/workspace/answer.json` produced and graded by `tests/test.sh`

## Failure Breakdown (vs. Blind Reference Solver)

| Check | `gpt-6.3-astra (xhigh)` | Blind Reference Solver (`solution/solve.sh`, `14.6 s`) | Tolerance |
|---|---:|---:|---:|
| Throws passing all 3 limits | **12 / 16** | **16 / 16** | `16 / 16` |
| Max `|ΔY_mm|` (depth) | **34.91 mm** (`throw_01`) | **10.49 mm** | `≤ 20.0 mm` |
| Max `|ΔZ_mm|` (height) | 6.62 mm (`throw_11`) | 7.03 mm | `≤ 15.0 mm` |
| Max `|Δt_hit_ms|` (arrival) | 3.46 ms (`throw_15`) | 2.77 ms | `≤ 6.0 ms` |
| `depth_order` (16 throws) | **Failed** (6 positions swapped) | **Exact** | Exact |
| `height_order` (16 throws) | Passed | **Exact** | Exact |
| `arrival_order` (16 throws) | **Failed** (`throw_15` ↔ `throw_07`) | **Exact** | Exact |

### Failed Throws (`|ΔY_mm| > 20 mm`)

- `throw_01`: predicted `Y_mm = 1239.80` vs GT `1274.71` (`|ΔY| = 34.91 mm`)
- `throw_16`: predicted `Y_mm = 1174.80` vs GT `1201.66` (`|ΔY| = 26.86 mm`)
- `throw_11`: predicted `Y_mm = 1254.20` vs GT `1278.32` (`|ΔY| = 24.12 mm`; trajectory Step 34 explicitly notes early-frame distractor pick-up in the left panel during overlap)
- `throw_15`: predicted `Y_mm = 1200.90` vs GT `1223.61` (`|ΔY| = 22.71 mm`; also caused `arrival_order` swap with `throw_07`)
- Near-limit misses avoided narrowly: `throw_02` (`19.72 mm`), `throw_03` (`19.65 mm`).

## Root Cause Analysis

Unlike v1 (which used reversible integer lifting shears), v2 removes native pixel-lattice periodicity (`lattice_audit.json`: max harmonic `0.019`) and overlays three real ATIS stereo recordings per query with designated opposite-direction crossings passing within `5 px` in both views simultaneously. Although `gpt-6.3-astra (xhigh)` built a full stereo ballistic-and-bounce fitting pipeline over 148 steps, subtle event-rim contamination near bounce/crossing overlaps and imperfect unrectified stereo disparity-vs-radius fusion introduced `22.7–34.9 mm` range bias on four throws and broke both `depth_order` and `arrival_order`.
