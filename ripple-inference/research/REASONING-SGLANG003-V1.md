# SGLang003: long-reasoning v1 diagnostics

All three short-context, concurrency-one tasks reached the natural 16,384-token output cap without a final answer. Correctness is **inconclusive for all three**; none qualifies for speed ranking. No forced minimum length was used. The measured rates below exclude prefill and final output, but are diagnostic, not successful-task performance or proof of speculative acceleration.

| Task | Interior tokens / seconds | Full interior TPS | First512 TPS | Early / middle / late window TPS | Window p10 / median / p90 TPS |
|---|---:|---:|---:|---:|---:|
| Domino | 16,372 / 174.10 | 94.04 | 50.14 | 65.93 / 117.07 / 116.44 | 55.04 / 116.64 / 117.39 |
| Scheduling | 16,370 / 263.36 | 62.16 | 64.75 | 58.65 / 60.43 / 69.37 | 55.51 / 60.87 / 72.50 |
| CRT | 16,363 / 209.45 | 78.12 | 60.05 | 75.81 / 72.53 / 92.55 | 63.74 / 79.98 / 94.99 |

Domino begins near 50TPS and settles near 117TPS, but its late output contains an exact repeated-line loop: 993 consecutive identical nonempty lines. This fast plateau must not be presented as useful reasoning progress. Scheduling varies more modestly, rising to 69.37TPS in late windows while remaining unfinished. CRT varies substantially and reaches 92.55TPS in late windows; its tail contains the correct candidate and count but keeps rechecking instead of returning an answer.

There are 15 complete nonoverlapping windows per task, each ending on the first actual counter observation reaching 1,024 tokens. The actual count may overshoot; no token/time interpolation is used. Early/middle/late are token-midpoint thirds. Nearest-rank percentiles describe these windows, not independent trials. The incomplete tails of 1,000/978/959 tokens are retained in JSON and excluded from window summaries. The first512 windows contain 513/512/512 actual tokens, respectively.

## Whole-request speculative decoding

| Task | Verification rounds | Verifier-accepted drafts | Nominal proposals | Accepted / nominal |
|---|---:|---:|---:|---:|
| Domino | 2,550 | 13,839 | 17,850 | 77.53% |
| Scheduling | 3,863 | 12,524 | 27,041 | 46.31% |
| CRT | 3,074 | 13,311 | 21,518 | 61.86% |

These counters cover whole requests. SGLang synthesizes nominal proposals as verification rounds×7; actual proposed/verified counts are unavailable. Accepted counts are recorded before terminal trimming and may include unused suffix tokens. No acceptance is attributed to a reasoning window. The 9,487 summed request rounds match the server's completed-request verification-counter delta. A matched speculation-off run is required to measure speculative speedup.

The run's sampled whole-GPU NVML peak was **68,729,962,496 bytes (68.730GB)**, below 70,000,000,000, with all 2,398 samples using NVML total-minus-free. Memory passed this run's gate; output quality did not. These short prompts do not establish 128K performance or concurrency-two performance.

Source: `outputs/ripple-inference/results/baseline-sglang-dflash-fp8kv-003/reasoning-speed-c1`. The companion JSON preserves exact counters, endpoints, hashes, repetition diagnostics and exclusions; the CSV contains 45 window transitions. No GPU or server changes were made for this analysis.
