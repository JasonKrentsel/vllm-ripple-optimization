# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-width15-poda-023\matrix003-reasoning-short-c1`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-width15-draft-flashinfer-bf16-025\matrix003-reasoning-short-c1`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 | qualified | pass / pass | 5522 / 5522 | 99.223 / 93.902 | 93.619 / 86.435 | 0.946 | 0.923 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / A | 5 | 83.585 / 94.554 / 141.663 | 88.870 / 92.166 / 141.663 |
| reasoning_v2_schedule_6jobs-short-c1-r0 / 0 / B | 5 | 79.430 / 87.500 / 134.513 | 83.272 / 88.624 / 134.513 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `68336484352` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67609493504` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
