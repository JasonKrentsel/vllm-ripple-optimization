# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\fp8-profile\ripple-inference\results\candidate-vllm-draft-fp8-matrix-016\replay128k-c2-001\warm\matrix003-reasoning-128k-c2`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-width15-poda-023\replay128k-c2-001\warm\matrix003-reasoning-128k-c2`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 | qualified | pass / pass | 7024 / 4386 | 84.575 / 80.706 | 79.345 / 78.568 | 0.954 | 0.990 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 | qualified | pass / pass | 4947 / 4449 | 79.936 / 76.247 | 79.696 / 80.376 | 0.954 | 1.009 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / A | 6 | 77.034 / 80.679 / 92.229 | 78.355 / 84.235 / 91.761 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / B | 4 | 72.199 / 72.401 / 111.631 | 72.199 / 75.450 / 111.631 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / A | 4 | 72.458 / 74.642 / 92.723 | 73.532 / 75.295 / 92.723 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / B | 4 | 67.038 / 72.783 / 89.417 | 76.593 / 69.801 / 89.417 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67942940672` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67917774848` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
