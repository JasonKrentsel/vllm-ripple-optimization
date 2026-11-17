# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\baseline-sglang-dflash-fp8kv-003\reasoning-v2-speed-c1`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\baseline-vllm-dflash-fp8kv-005\reasoning-v2-speed-c1`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 | comparison_unavailable | pass / inconclusive | 7158 / 16384 | 69.795 / 112.348 | 69.559 / 104.312 | unavailable | unavailable |

Unavailable reasons: Matched-run setting differs: cache_label

| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 | comparison_unavailable | pass / pass | 3643 / 5226 | 55.683 / 93.241 | 56.264 / 99.960 | unavailable | unavailable |

Unavailable reasons: Matched-run setting differs: cache_label


## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / A | 6 | 53.725 / 66.252 / 81.798 | 64.874 / 68.099 / 79.970 |
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / B | 15 | 97.220 / 112.533 / 137.956 | 103.451 / 111.042 / 124.761 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / A | 3 | 52.557 / 52.731 / 59.069 | 52.557 / 52.731 / 59.069 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / B | 5 | 83.004 / 90.477 / 120.041 | 88.169 / 90.477 / 101.290 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `69316444160` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67664019456` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.
- reasoning_v2_assignment_6x6-short-c1-r0 / 0: alias A `ripple-redhat-sglang-candidate`, B `ripple`; permitted by verified common target manifest: `True`.
- reasoning_v2_schedule_6jobs-short-c1-r0 / 0: alias A `ripple-redhat-sglang-candidate`, B `ripple`; permitted by verified common target manifest: `True`.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
