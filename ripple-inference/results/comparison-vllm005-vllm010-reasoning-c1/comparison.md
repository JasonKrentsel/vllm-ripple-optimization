# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\baseline-vllm-dflash-fp8kv-005\reasoning-v2-speed-c1`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\candidate-vllm-b12x-fp8kv-010\reasoning-v2-speed-c1`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 | matched_not_qualified | inconclusive / inconclusive | 16384 / 16384 | 112.348 / 117.351 | 104.312 / 112.281 | 1.045 | 1.076 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 | qualified | pass / pass | 5226 / 8448 | 93.241 / 90.101 | 99.960 / 91.626 | 0.966 | 0.917 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / A | 15 | 97.220 / 112.533 / 137.956 | 103.451 / 111.042 / 124.761 |
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / B | 15 | 93.550 / 119.678 / 139.307 | 101.829 / 120.800 / 131.549 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / A | 5 | 83.004 / 90.477 / 120.041 | 88.169 / 90.477 / 101.290 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / B | 8 | 76.496 / 89.777 / 109.700 | 83.311 / 93.775 / 94.690 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67664019456` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67330572288` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
