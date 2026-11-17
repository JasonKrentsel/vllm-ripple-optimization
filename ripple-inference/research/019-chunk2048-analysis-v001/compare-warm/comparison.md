# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\benchmark-validation\ripple-inference\results\candidate-vllm-draft-fp8-matrix-016\replay128k-c2-001\warm\matrix003-reasoning-128k-c2`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-chunk2048-019\replay128k-c2-001\warm\matrix003-reasoning-128k-c2`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 | qualified | pass / pass | 7024 / 3442 | 84.575 / 81.726 | 79.345 / 73.980 | 0.966 | 0.932 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 | qualified | pass / pass | 4947 / 3027 | 79.936 / 79.177 | 79.696 / 78.221 | 0.991 | 0.981 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / A | 6 | 77.034 / 80.679 / 92.229 | 78.355 / 84.235 / 91.761 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / B | 3 | 74.348 / 78.381 / 87.885 | 74.348 / 78.381 / 87.885 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / A | 4 | 72.458 / 74.642 / 92.723 | 73.532 / 75.295 / 92.723 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / B | 2 | 72.161 / 72.161 / 73.131 | 73.131 / 72.161 / unavailable |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67942940672` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `68223959040` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
