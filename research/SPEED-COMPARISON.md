# Offline output-speed comparison

The standalone comparison tool is in `work/speed-compare/`. It reads saved artifacts only: it does not contact a server, load a tokenizer, install dependencies, or use a GPU. The running `speed-bench` harness is unchanged.

```text
python speed-compare/compare_speed.py RUN_A RUN_B --output NEW_COMPARISON_DIRECTORY
```

The output directory must be empty. Outputs are `comparison.json`, `comparison.md`, and `reasoning-windows.csv`. To inspect the variation in one saved run before a second configuration is available, pass that run as both A and B; the resulting ratio of one is merely a self-comparison. The exit code is zero only when every retained case qualifies. Nonzero therefore includes ordinary correctness failures or truncations, not only command errors.

## Matching and qualification

Comparisons require identical prepared messages, task definitions, output limits, explicit temperature, and actual request payloads. The SGLang-only request for speculative token details is the one allowed payload difference. Recorded tokenizer and measurement-source hashes must match; reasoning comparisons also require a recorded oracle hash. Hash checks use recorded file identities, independent of their absolute deployment paths. The tool checks the actual request against its prepared fixture and verifies the offline reasoning interior against the frozen harness metric.

Any identity or instrumentation mismatch yields `comparison_unavailable` and suppresses ratios. Cases absent from either run, incomplete runs, and transport failures remain in the result. Missing evidence is not treated as zero or a passing result. The tool does not re-run the correctness oracle; it preserves its recorded outcome.

Engine and server configuration differences are allowed and reported through argument differences and any supplied server-manifest path/hash. This is a comparison of deployable configurations. Matching tokenizer files alone cannot establish identical model weight bytes, and absent server-manifest evidence remains explicitly absent.

A matching but incorrect, truncated, too-short, forced-length, over-memory, or nonoverlapping concurrency-two case is `matched_not_qualified`. Observed ratios remain available as diagnostic evidence, while qualified ratios are null. Memory remains a separate pass/fail gate: complete sampled NVML `total - free` evidence, with the recorded ceiling no higher than 70,000,000,000 bytes. A lower memory peak does not improve a speed score. The tool does not select a winning configuration automatically.

## Reasoning-only rates

The main reasoning rate uses cumulative server token-count changes entirely inside the first reasoning block. It excludes prefill, final answers, counts shared by reasoning and content/tool chunks, and the first and last pure reasoning counter observations. Duplicate counts are not summed. Decreasing counts, invalid timestamps, or a mismatch with final usage invalidate the measurement. These are client-observed delivery intervals, not device kernel timings.

Two paired rates are retained:

- Full reasoning-interior tokens divided by its measured duration.
- The first window reaching 512 tokens within that same interior. It ends on an actual observed count, so its exact size can exceed 512 tokens.

Natural completion length, interior length, available server reasoning counts, truncation status, and correctness are reported separately for A and B. A full-interval comparison can cover different answer lengths and reasoning paths. The first512 window reduces length bias but does not make generated content identical.

Concurrency-two aggregate rates use the sum of the two measured token deltas divided by the union of their phase intervals. The enclosing wall interval is also retained. Positive overlap is required to qualify a concurrency-two speed comparison; client-observed overlap alone does not prove simultaneous GPU kernel execution.

## Speed variation across the reasoning block

The offline helper partitions the conservative reasoning interior into nonoverlapping windows targeting 1,024 tokens. Each window ends at the first actual cumulative-count observation that reaches its target. Its actual token count, duration, overshoot, and rate are saved. That endpoint becomes the next anchor; counts and durations are never interpolated. The incomplete final tail is recorded separately and excluded from window percentiles.

The report includes nearest-rank p10, median, and p90 window rates and pooled rates for early, middle, and late windows. Position is determined by a window's token midpoint within the full observed interior. These percentiles describe windows of one answer, not statistically independent repeated experiments or latency percentiles.

The CSV exposes every complete window, including counter/time endpoints, so acceleration or slowdown during reasoning can be inspected directly. No whole-request speculative acceptance count is assigned to one window or to the reasoning phase. Raw and normalized whole-request metrics are retained with their engine-specific denominator definitions.

## Local validation

Ten CPU tests passed. They cover matched pairs, actual CLI artifact generation, prompt/output-cap/temperature mismatches, tokenizer and measurement-hash mismatches, allowed engine instrumentation differences, truncation and incorrect-answer retention, missing cases, rejection of fallback memory evidence, concurrency-two nonoverlap, burst deduplication, shared phase boundaries, window overshoot without interpolation, incomplete tails, speed transitions, and invalid cumulative counts/timestamps. No remote run was performed by this tool's author.
