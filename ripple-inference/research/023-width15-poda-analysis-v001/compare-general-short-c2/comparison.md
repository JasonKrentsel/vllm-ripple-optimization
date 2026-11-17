# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\fp8-profile\ripple-inference\results\candidate-vllm-draft-fp8-matrix-016\matrix003-general-short-c2`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-width15-poda-023\matrix003-general-short-c2`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| catalog_normalization_96-short-c2-r0 / 0 | qualified | pass / pass | 4980 / 5246 | 172.292 / 243.132 | 150.186 / 156.485 | 1.411 | 1.042 |
| catalog_normalization_96-short-c2-r0 / 1 | qualified | pass / pass | 5029 / 4189 | 167.904 / 247.261 | 133.526 / 182.335 | 1.473 | 1.366 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| catalog_normalization_96-short-c2-r0 / 0 / A | 4 | 143.631 / 162.324 / 197.204 | 162.324 / 166.181 / 182.285 |
| catalog_normalization_96-short-c2-r0 / 0 / B | 4 | 183.908 / 189.030 / 379.766 | 183.908 / 225.886 / 379.766 |
| catalog_normalization_96-short-c2-r0 / 1 / A | 4 | 135.821 / 165.384 / 197.235 | 135.821 / 179.879 / 167.808 |
| catalog_normalization_96-short-c2-r0 / 1 / B | 3 | 192.585 / 215.980 / 282.472 | 215.980 / 192.585 / 282.472 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67773071360` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67750002688` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
