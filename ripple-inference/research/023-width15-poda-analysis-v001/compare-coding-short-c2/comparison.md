# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\fp8-profile\ripple-inference\results\candidate-vllm-draft-fp8-matrix-016\matrix003-coding-short-c2`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-width15-poda-023\matrix003-coding-short-c2`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| utility_module_four_repairs-short-c2-r0 / 0 | qualified | pass / pass | 5287 / 5607 | 119.172 / 133.712 | 105.205 / 99.899 | 1.122 | 0.950 |
| utility_module_four_repairs-short-c2-r0 / 1 | qualified | pass / pass | 6984 / 5464 | 115.320 / 135.535 | 99.549 / 123.119 | 1.175 | 1.237 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| utility_module_four_repairs-short-c2-r0 / 0 / A | 4 | 103.615 / 109.249 / 124.644 | 106.515 / 124.644 / 109.249 |
| utility_module_four_repairs-short-c2-r0 / 0 / B | 5 | 99.430 / 131.687 / 187.381 | 107.526 / 131.687 / 156.131 |
| utility_module_four_repairs-short-c2-r0 / 1 / A | 6 | 98.251 / 111.629 / 125.097 | 100.032 / 117.967 / 118.824 |
| utility_module_four_repairs-short-c2-r0 / 1 / B | 4 | 108.909 / 121.255 / 188.562 | 114.745 / 121.394 / 188.562 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67773071360` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67917774848` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
