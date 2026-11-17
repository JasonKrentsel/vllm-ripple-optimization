# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-width15-poda-023\replay128k-c2-001\warm\matrix003-reasoning-128k-c2`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-width15-draft-flashinfer-bf16-025\replay128k-c2-001\warm\matrix003-reasoning-128k-c2`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 | qualified | pass / pass | 4386 / 4271 | 80.706 / 75.502 | 78.568 / 76.410 | 0.936 | 0.973 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 | qualified | pass / pass | 4449 / 4333 | 76.247 / 82.152 | 80.376 / 102.497 | 1.077 | 1.275 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / A | 4 | 72.199 / 72.401 / 111.631 | 72.199 / 75.450 / 111.631 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / B | 4 | 67.326 / 70.612 / 90.895 | 70.612 / 70.225 / 90.895 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / A | 4 | 67.038 / 72.783 / 89.417 | 76.593 / 69.801 / 89.417 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / B | 4 | 67.724 / 81.758 / 95.205 | 81.758 / 77.996 / 95.205 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67917774848` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67779362816` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
