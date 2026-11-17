# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\benchmark-validation\ripple-inference\results\candidate-vllm-draft-fp8-matrix-016\replay128k-c2-001\cold\matrix003-reasoning-128k-c2`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-prefillfair-020\replay128k-c2-001\cold\matrix003-reasoning-128k-c2`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 | qualified | pass / pass | 6563 / 2243 | 89.987 / 72.692 | 73.820 / 74.099 | 0.808 | 1.004 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 | qualified | pass / pass | 2761 / 4996 | 41.803 / 82.843 | 13.440 / 80.136 | 1.982 | 5.963 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / A | 6 | 70.777 / 95.392 / 106.649 | 73.087 / 100.710 / 99.612 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / B | 2 | 71.297 / 71.297 / 72.879 | 71.297 / unavailable / 72.879 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / A | 2 | 22.623 / 22.623 / 77.259 | 22.623 / 77.259 / unavailable |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / B | 4 | 76.025 / 76.637 / 96.268 | 76.329 / 79.757 / 96.268 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67940843520` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `68301553664` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
