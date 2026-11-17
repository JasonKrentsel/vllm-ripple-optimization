# SGLang 0.5.19 benchmark API and metric audit

Status: **source-supported, runtime validation pending**. This audit used release commit `0bcd822377da7b5718e674eaf9c870d349424dd1`, not upstream main. It makes no claim that the complete Ripple serving configuration has passed. Source snapshots are in `evidence/sgl0519*` beside this document. No remote changes or GPU runs were performed.

## Request compatibility

The original capacity request controls can be retained:

| OpenAI chat field | Exact implementation |
|---|---|
| `ignore_eos: true` | Declared boolean; forwarded unchanged into sampling parameters. |
| `min_tokens: N` | Declared integer; translated to internal `min_new_tokens: N`. |
| `max_tokens: N` or `max_completion_tokens: N` | Translated to internal `max_new_tokens`; completion spelling takes precedence when nonzero. |
| `return_spec_tokens_details: true` | Enables the per-request extension described below. |
| `messages[].reasoning_content` | Declared assistant-history field; the Ripple template consumes it. See `reasoning-history.md` for the exact shared rendering path. |

These are supported fields, not silently ignored vLLM-only controls. The sampling class validates that the minimum is nonnegative and does not exceed the maximum. `ignore_eos` bypasses token-based termination, including configured stop-token IDs. It does not disable every possible stop mechanism: stop strings, a completed grammar, length limits, cancellation, and errors still need separate treatment. Capacity probes should omit stop strings and grammars and verify actual output length and finish reason. [Chat request and translation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/protocol.py#L864), [sampling validation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/sampling/sampling_params.py), [termination](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/schedule_batch.py#L1585).

## Per-request speculative statistics

Send `return_spec_tokens_details: true` on SGLang requests. For streaming chat, the final extension is its own SSE event at **response level**, with `choices: []` and `sglext.spec_tokens_details`. It precedes the optional usage event and `[DONE]`. Its presence does not depend on `stream_options.include_usage`. Nonstream chat uses the same response-level path. [Streaming and nonstream assembly](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/serving_chat.py#L1735).

For `n=1`, the value is an object. For `n>1`, it is an array ordered by choice index, with missing details filtered out. Preserve the full extension and array; do not assume array positions identify every choice if its length is less than `n`. The schema has these fields, defaulting to scalar zero or an empty list:

```json
{
  "spec_accept_rate": 0.25,
  "spec_accept_length": 2.0,
  "spec_cap_length": 0.0,
  "spec_block_accept_length": 0.0,
  "spec_num_correct_drafts": 4,
  "spec_num_proposed_drafts": 16,
  "spec_verify_ct": 4,
  "spec_correct_drafts_histogram": [1, 2, 1],
  "spec_cap_lens_histogram": []
}
```

This is a **synthetic schema fixture**, not a measured response. It illustrates four verification rounds, four verifier-accepted drafts, and a configured five-slot block containing four draft candidates plus a bonus/anchor slot. [Exact schema](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/protocol.py#L418).

### Normalize only established semantics

| Raw field | Recommended normalized meaning |
|---|---|
| `spec_verify_ct` | Measured verification rounds for this request. Summing across requests gives request-rounds, not physical batched target forward calls. |
| `spec_num_correct_drafts` | Verifier-accepted draft tokens, excluding bonus tokens. May include a terminal suffix later discarded before emission. |
| `spec_num_proposed_drafts` | **Nominal** proposals: `verify_ct * (configured speculative_num_draft_tokens - 1)`. It is synthesized, not an instrumented proposed/verified-token counter. |
| `spec_accept_rate` | Accepted drafts divided by the nominal proposal count. Preserve as a server-reported rate. |
| `spec_accept_length` | `completion_tokens / verify_ct`. Preserve separately from a counter-derived verifier acceptance length. |
| `spec_correct_drafts_histogram[k]` | Number of rounds with exactly `k` verifier-accepted drafts, excluding the bonus. |
| `spec_cap_length`, `spec_block_accept_length`, `spec_cap_lens_histogram` | Preserve raw. These describe DSpark capped/full-block verification behavior and must not be recast as ordinary emitted-token counts. |

The proposal denominator is computed from the current configured width; it can be misleading when widths change. Set normalized actual proposed and actually verified draft-token counts to **unknown**, with `denominator_kind: configured_width_times_rounds` for the nominal field. Do not substitute the nominal value into vLLM's measured verified-token denominator. [Per-request formulas](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/tokenizer_manager.py#L2785).

The spec-v2 result processor derives accepted drafts from raw `accept_lens - 1`, then increments counters for active, non-retracted requests. Grammar completion can shorten the retained token sequence without reducing these verifier counts. Therefore `1 + accepted_drafts / rounds` describes verifier acceptance including a nominal bonus, not necessarily emitted useful tokens. Output length and latency remain independently measured. Histogram checks, when present, are `sum(histogram) == rounds` and `sum(k * histogram[k]) == accepted_drafts`. Absent extensions are unknown, not evidence of zero acceptance. [Counter updates and grammar trimming](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/batch_result_processor.py#L700), [histogram updates](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/schedule_batch.py#L1337).

## Prometheus mapping

The frozen vLLM-oriented regex misses most relevant SGLang series. This is a harness compatibility gap, not missing engine support.

| Metric | Type and use |
|---|---|
| `sglang:num_running_reqs` | Gauge: observed concurrent running requests. |
| `sglang:num_queue_reqs` | Gauge: waiting scheduler requests. |
| `sglang:num_grammar_queue_reqs` | Gauge: grammar compilation queue. |
| `sglang:num_retracted_requests_total` | Counter: take before/after deltas for retraction events. |
| `sglang:num_retracted_input_tokens_total`, `sglang:num_retracted_output_tokens_total` | Counters: associated retracted-token totals. |
| `sglang:num_retracted_reqs` | Legacy gauge; do not substitute it for the event counter. |
| `sglang:spec_verify_calls_total` | Counter of finished requests' accumulated verification rounds; published on request completion, not every verify step. |
| `sglang:spec_accept_length`, `sglang:spec_accept_rate` | Interval gauges, not cumulative counters. |
| `sglang:spec_num_steps`, `sglang:spec_num_draft_tokens` | Gauges of **configuration**, not measured steps/tokens. |
| `sglang:token_usage` | Maximum utilization among full-attention, sliding-window, and Mamba pools. |
| `sglang:full_token_usage`, `sglang:swa_token_usage` | Individual KV-pool utilization ratios. |
| `sglang:kv_cache_memory_usage_gb` | KV allocation metric, not whole-device memory; preserve raw unless its unit conversion is independently verified. |

Scheduler labels are `model_name`, `engine_type`, `tp_rank`, `pp_rank`, `moe_ep_rank`, plus optional `dp_rank`, `priority`, and configured extras. With priority scheduling, select `priority=""` for scheduler totals; summing it with individual-priority series double-counts. On this single GPU, select the sole rank-zero scheduler. The tokenizer's verification counter uses model/engine labels and optional priority/custom labels, without scheduler ranks. [Collector declarations and labels](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/observability/metrics_collector.py#L277), [tokenizer labels and finish reporting](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/tokenizer_manager.py#L699).

Scheduler acceptance length is `(accepted_drafts + request_rounds) / request_rounds`; its acceptance rate uses nominal configured candidate width. These differ from the per-request completion-based acceptance length. Running/queue gauges update at prefill, periodic `decode_log_interval` reporting, and idle transitions. Faster scraping does not guarantee per-step freshness. Preserve timestamps and combine gauge evidence with overlapping independent response streams. No cache ratio or server allocation gauge proves the 70,000,000,000-byte whole-GPU limit; retain independent device telemetry. [Scheduler reporting formulas and cadence](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/metrics_reporter.py#L788).

## Integration and runtime checks still required

1. Bench-v2 should request details only for SGLang, retain every raw SSE event and `sglext`, parse extension events even with empty `choices`, and preserve per-choice arrays.
2. Record measured accepted drafts and request verification rounds; expose nominal proposals separately; leave actual proposed/verified-token counts unknown.
3. Save raw Prometheus snapshots alongside normalized gauges and counter deltas. Record counter resets instead of treating a negative delta as success.
4. Runtime-check schema, histogram consistency, nonstream/stream extension delivery, capacity sampling controls, two running independent requests, retraction deltas, and whole-GPU peak memory.
5. A stream lacking speculative details should fail instrumentation coverage, not automatically fail engine compatibility. Establish whether speculation ran and whether the request flag was honored before drawing a conclusion.

Exact mapping and terminal-trimming caveats were sent to the benchmark-harness agent. No harness files were edited by this audit.
