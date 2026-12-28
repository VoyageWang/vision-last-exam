# Offline §2.2 Frontier Evaluation Log (`gpt-6.3-astra`, `xhigh`)

- **Task ID:** `forensics-writer-attr-001`
- **Harness:** `harbor==0.31.0` (`--agent codex --env docker --model openai/gpt-6.3-astra --effort xhigh --ak disable_web_search=true`, strictly offline, `0` outbound network calls, `0` API/HTTP errors)
- **Result:** **`reward = 0`**
- **Compute:** `120` ATIF steps · `33m 14s` wall time · `13,394,801` total tokens (`16,802` reasoning tokens)

## Failure Attribution

Resolved `32 / 32` (`100%`) random `180°` scan orientations accurately (`0` orientation errors), isolating all `5 / 32` errors (`27 / 32` exact: `12 / 16` `blockcaps_to_natural`, `15 / 16` `disguised_to_natural`) to pure writer-style and open-set distractor confusion: dropped true active writer `natural_26` and selected unused distractor `natural_01` for `disguised_01` and `blockcaps_02`, triggering a 4-writer displacement chain in `blockcaps_to_natural` (`blockcaps_02/04/09/15`).

## Verifier Report (`verifier/report.json`)

```json
{
  "reward": 0,
  "matches": {
    "blockcaps_to_natural": 12,
    "disguised_to_natural": 15
  },
  "exact_matches": 27,
  "total": 32
}
```

## Graded Submission (`answer.json`)

```json
{
  "blockcaps_to_natural": {
    "blockcaps_01": "natural_11",
    "blockcaps_02": "natural_01",
    "blockcaps_03": "natural_05",
    "blockcaps_04": "natural_12",
    "blockcaps_05": "natural_16",
    "blockcaps_06": "natural_27",
    "blockcaps_07": "natural_13",
    "blockcaps_08": "natural_28",
    "blockcaps_09": "natural_21",
    "blockcaps_10": "natural_08",
    "blockcaps_11": "natural_20",
    "blockcaps_12": "natural_03",
    "blockcaps_13": "natural_02",
    "blockcaps_14": "natural_25",
    "blockcaps_15": "natural_15",
    "blockcaps_16": "natural_14"
  },
  "disguised_to_natural": {
    "disguised_01": "natural_01",
    "disguised_02": "natural_03",
    "disguised_03": "natural_25",
    "disguised_04": "natural_14",
    "disguised_05": "natural_08",
    "disguised_06": "natural_28",
    "disguised_07": "natural_27",
    "disguised_08": "natural_02",
    "disguised_09": "natural_20",
    "disguised_10": "natural_11",
    "disguised_11": "natural_12",
    "disguised_12": "natural_21",
    "disguised_13": "natural_15",
    "disguised_14": "natural_05",
    "disguised_15": "natural_13",
    "disguised_16": "natural_16"
  }
}
```
