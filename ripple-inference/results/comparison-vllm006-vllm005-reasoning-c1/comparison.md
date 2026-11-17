# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\control-vllm-fp8kv-nospec-006\reasoning-v2-speed-c1`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\ripple-inference\results\baseline-vllm-dflash-fp8kv-005\reasoning-v2-speed-c1`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 | matched_not_qualified | inconclusive / inconclusive | 16384 / 16384 | 29.295 / 112.348 | 29.339 / 104.312 | 3.835 | 3.555 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 | qualified | pass / pass | 5522 / 5226 | 29.395 / 93.241 | 29.450 / 99.960 | 3.172 | 3.394 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / A | 15 | 29.199 / 29.308 / 29.397 | 29.386 / 29.299 / 29.206 |
| reasoning_v2_assignment_6x6-short-c1-r0 / 0 / B | 15 | 97.220 / 112.533 / 137.956 | 103.451 / 111.042 / 124.761 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / A | 5 | 29.365 / 29.397 / 29.438 | 29.425 / 29.388 / 29.365 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / B | 5 | 83.004 / 90.477 / 120.041 | 88.169 / 90.477 / 101.290 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67984228352` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67664019456` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
