# Prefill chunk 512: retain as experiment, do not promote

Only `max-num-batched-tokens` changed from 1024 in FP8 draft reference016 to512. Target weights, FP8 target KV, FP8 per-channel draft weights, BF16 draft KV, width7, model revisions, dependencies, graph coverage and memory guard stayed fixed. Exact deployed inputs are in the immutable manifest and TAR. No vLLM source modification was applied.

Four feature probes passed. The independent 128K-window cold pair and exact-prompt warm replay both passed their natural correctness, strict streaming usage and sampled memory checks. Short C1 reasoning also passed naturally. Whole-run sampled peak was68,103,766,016bytes; shutdown was clean. The strict near-full dual-context capacity test was not repeated, so this candidate has not passed every promotion gate.

| Measurement | Reference016 | Chunk512 experiment018 |
|---|---:|---:|
| Short C1 reasoning interior TPS |96.6517|97.5037|
| Cold long-pair aggregate reasoning TPS |84.2022|77.1556|
| Warm long-pair aggregate reasoning TPS |143.9501|142.9540|

These are single observations, with different natural output trajectories for the long pairs. They do not establish a causal kernel regression or a statistically significant short-context improvement. Chunk512 improved the leading cold request's first512-token window in this observation, but increased both cold first-output times and did not improve the primary whole-pair output-speed objective. Keep016 as the tuning reference; do not change the recommended configuration from this evidence. Independent request/output identity and overlap analysis follows separately.

Remote final archive SHA256: `998a552d670d08080889f09a550af1d2c707878a180e21fecc897dd279d8558a`. Archive downloaded and verified locally before extraction. Failed or slower candidates remain preserved rather than erased.
