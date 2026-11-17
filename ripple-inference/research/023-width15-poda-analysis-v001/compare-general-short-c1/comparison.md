# Saved output-speed comparison

A: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\fp8-profile\ripple-inference\results\candidate-vllm-draft-fp8-matrix-016\matrix003-general-short-c1`
B: `C:\Users\Jason\Documents\Codex\2026-11-16\do-you\outputs\worktrees\pod-a-prefill\ripple-inference\results\candidate-vllm-fp8-width15-poda-023\matrix003-general-short-c1`

Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.

| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |
|---|---|---|---|---|---|---|---|
| catalog_normalization_96-short-c1-r0 / 0 | qualified | pass / pass | 5249 / 5054 | 171.597 / 268.246 | 133.919 / 202.593 | 1.563 | 1.513 |

## Reasoning-window variation

Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.

| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |
|---|---|---|---|
| catalog_normalization_96-short-c1-r0 / 0 / A | 4 | 147.897 / 167.343 / 188.337 | 147.897 / 173.689 / 188.337 |
| catalog_normalization_96-short-c1-r0 / 0 / B | 4 | 186.090 / 226.495 / 387.052 | 226.495 / 251.681 / 287.253 |

Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.

## Memory and configuration

- A: memory gate `True`, sampled peak `67643047936` bytes, source `nvml_total_minus_free`.
- B: memory gate `True`, sampled peak `67617882112` bytes, source `nvml_total_minus_free`.

Served-alias identity proof supplied: `True`; verified metadata hash chain passed: `True`. This checks recorded metadata, without rehashing model weights or querying a live process.

Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv.
