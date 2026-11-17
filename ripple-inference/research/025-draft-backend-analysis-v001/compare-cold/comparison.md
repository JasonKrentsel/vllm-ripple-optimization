# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-width15-poda-023\replay128k-c2-001\cold\matrix003-reasoning-128k-c2`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-width15-draft-flashinfer-bf16-025\replay128k-c2-001\cold\matrix003-reasoning-128k-c2`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 | qualified | pass / pass | 3841 / 3841 | 73.236 / 72.233 | 84.355 / 84.123 | 0.986 | 0.997 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 | qualified | pass / pass | 4639 / 4842 | 50.231 / 51.844 | 13.545 / 13.429 | 1.032 | 0.991 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / A | 3 | 64.464 / 70.016 / 78.418 | 70.016 / 64.464 / 78.418 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 0 / B | 3 | 63.761 / 68.706 / 77.090 | 68.706 / 63.761 / 77.090 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / A | 4 | 22.902 / 65.516 / 105.534 | 22.902 / 66.608 / 105.534 |
| reasoning_v2_schedule_6jobs-128k-c2-r0 / 1 / B | 4 | 22.586 / 70.820 / 90.043 | 34.284 / 83.605 / 90.043 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67917774848` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67779362816` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
