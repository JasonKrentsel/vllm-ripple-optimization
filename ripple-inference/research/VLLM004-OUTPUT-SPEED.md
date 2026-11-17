# vLLM004 archived output-speed evidence

This analysis uses `outputs/ripple-inference/results/baseline-vllm-dflash-fp8kv-004/`. Output tokens/second is the optimization objective. The 70,000,000,000-byte memory ceiling and correctness/features are qualification gates, not scores; using less memory earns no performance credit.

## What the single-stream run actually measured

`agentic-tuning-c1-001` completed 12 tasks and 24 HTTP requests at concurrency 1. Ten tasks passed: general 2/4, reasoning 4/4, coding 4/4. All four coding tasks completed actual read/edit/test loops. Total output was 10035 server completion tokens over 91.610 seconds of suite wall time, or **109.54 output tokens/s including prefill, tool execution, and client gaps**. That is aggregate end-to-end output throughput, not decode speed.

The original harness used `(completion_tokens - 1) / (last semantic delta time - first semantic delta time)` as its generation-span estimate. SSE bursts can contain several tokens, and hidden/control/tool-serialization tokens need not align with those semantic endpoints. These archived figures must remain labeled estimates. They cannot be upgraded to exact token-by-token timings retrospectively.

| Category | Task correctness | Requests | Completion tokens/request | Pooled generation-span estimate | Median request generation-span estimate | Output / summed response wall | Median first semantic output |
|---|---:|---:|---:|---:|---:|---:|---:|
| General | 2/4 | 4 | 6–42 | 104.20 tokens/s | 110.30 tokens/s | 57.10 tokens/s | 141.8 ms |
| Reasoning | 4/4 | 4 | 569–2826 | 116.79 tokens/s | 114.61 tokens/s | 115.50 tokens/s | 168.2 ms |
| Coding/tool loop | 4/4 | 16 | 21–953 | 125.06 tokens/s | 177.18 tokens/s | 102.34 tokens/s | 247.0 ms |

Pooled estimates sum estimated post-first-token counts and divide by summed generation spans; they are not unweighted averages of request rates. Response-wall rates include each request's prefill/first-token delay. Task wall adds client tool/test work and is a supporting metric only.

The general requests are too short to establish sustained generation speed. Coding includes tiny tool-call bursts whose reported estimates reach **484.84 tokens/s**; those are especially sensitive to the mismatch between counted tokens and visible timing span. Restricting coding to its three requests with at least 256 output tokens gives **120.21 tokens/s pooled**, median **119.10**, range **113.46–134.76**, over 513–953 output tokens per request. This is more useful evidence, but is still the same imperfect archived estimator.

All four reasoning requests are longer than 256 output tokens and correct. Their output-generation estimates are **111.82–122.98 tokens/s**. They include both hidden reasoning and the final answer. The final usage reports reasoning counts of 2706, 1839, 1228, and 491 tokens respectively, but the stream only reported token usage at the end. Consequently, **a trustworthy reasoning-block-only token rate cannot be recovered from this archive**. Dividing those counts by semantic reasoning timestamps would retain burst/boundary ambiguity; the new measurement must use cumulative usage inside the reasoning block.

The two general failures are substantive. `general_field_projection` returned `ash:Bo` and the east-region `birch:Ada`, omitting west-region `iris:Li`. `general_time_order` returned extra explanation and the wrong final order `A,C,D,B`; the correct order is `A,C,B,D`. These failures prevent treating the whole 12-task suite as a qualifying quality pass. They must remain visible when comparing speed.

## Concurrency two and long context

There is no completed general/reasoning/code category benchmark at concurrency 2 in this archived run. `capacity-cold-001` is a separate forced-output capacity stress:

- Actual prompts: 128992 and 128991 tokens; each produced the forced 2048 completion tokens.
- Request wall times: 110.49 and 104.38 seconds; first semantic output at 87.34 and 42.74 seconds.
- Individual archived generation-span estimates: 88.49 and 33.22 tokens/s. The second span includes competing long-prefill/scheduling delays and is not a clean steady simultaneous-decode measurement.
- The pair produced 4096 tokens over 110.49 seconds: **37.07 aggregate output tokens/s including cold prefill**.
- The union of observed generation intervals lasts 67.74 seconds. Using the archived post-first-token estimate gives **60.44 aggregate tokens/s over that generation interval**, with 17.02 seconds of stream overlap. This remains an estimated client-stream metric, not two independent single-stream speed measurements.

The subsequent structured long-quality pair generated only 36 and 18 completion tokens. Retrieval passed, checksum failed, and both reported zero reasoning tokens under immediate JSON constraints. Its short outputs and failed checksum cannot serve as a reasoning-speed benchmark.

The supervisor recorded a whole-run peak of 68,416,176,128 bytes, below the 70 GB ceiling. That establishes the observed memory constraint for this configuration/run, with the documented sampling limitations. It does not improve the speed score.

## Minimum new measurement required

The fixed short general tasks and the original span estimator are insufficient for the updated output-speed objective. Both pinned engines support `stream_options:{include_usage:true,continuous_usage_stats:true}`. A standalone wrapper can use the frozen v2 client, preserve its full response stream, and compute `(C1-C0)/(t1-t0)` from increasing cumulative completion counters. Duplicate counts from reasoning/content fragments of one internal step must be deduplicated; the full first burst is excluded rather than assumed to contain one token.

For the new priority of **reasoning-only speed**, use a naturally long verifiable reasoning task, no forced minimum, and only cumulative-count intervals entirely inside the reasoning block. Exclude mixed reasoning/final bursts and the first/last reasoning-only bursts. Report the interior token count, duration, rate, boundary exclusions, final correctness, and truncation separately. Whole-request draft acceptance must not be attributed to reasoning without actual phase counters.

New code is staged under `work/speed-bench/`, with fresh reasoning fixtures/oracles under `work/reasoning-cases/`. The target comparison matrix is concurrency 1/2 across short, 8K-prompt, 32K-prompt, and near-128K-total windows. Every case records actual prompt plus output reserve; the 128K bucket must fit 131072 total tokens. Forced-length results are explicitly diagnostic and separate from natural-output correctness gates. Preserve task, sampling, context, cache condition, server pins, and measurement version across speculation-on/off runs.

No engine winner or speculation speedup is established here. SGLang and vLLM candidate stacks also differ in draft KV precision/window and dependency versions; a later cross-engine result is a deployable-stack comparison unless those variables are matched.

Reproduction: `python work/speed-bench/analyze_archived.py outputs/ripple-inference/results/baseline-vllm-dflash-fp8kv-004 --output outputs/benchmark-design/VLLM004-OUTPUT-SPEED.json`. The accompanying JSON retains unrounded category totals, request-length subsets, and capacity arithmetic.
