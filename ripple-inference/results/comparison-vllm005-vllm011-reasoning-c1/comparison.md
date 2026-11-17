# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\baseline-vllm-dflash-fp8kv-005\reasoning-v2-speed-c1`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\candidate-vllm-native-b12x-fp8kv-011\reasoning-v2-speed-c1`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 | matched_not_qualified | inconclusive / inconclusive | 16384 / 16384 | 112.348 / 109.848 | 104.312 / 102.480 | 0.978 | 0.982 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 | qualified | pass / pass | 5226 / 8448 | 93.241 / 84.530 | 99.960 / 85.517 | 0.907 | 0.856 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / A | 15 | 97.220 / 112.533 / 137.956 | 103.451 / 111.042 / 124.761 |
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / B | 15 | 85.885 / 111.876 / 129.565 | 94.723 / 113.352 / 123.733 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / A | 5 | 83.004 / 90.477 / 120.041 | 88.169 / 90.477 / 101.290 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / B | 8 | 71.295 / 84.049 / 104.035 | 78.016 / 87.754 / 89.035 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67664019456` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67351543808` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
