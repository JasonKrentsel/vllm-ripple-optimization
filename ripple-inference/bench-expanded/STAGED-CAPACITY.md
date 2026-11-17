# Demonstrating two independent near-limit active requests

Prepared November 16, 2026. These are proposed experiments and analysis helpers; none has run against the GPU. All serving lifecycle and GPU execution remain owned by the primary.

## What the existing test establishes

The frozen `capacity` mode creates distinct seeded archives with the local tokenizer/chat template, reserves output space within each 131072-token window, starts requests at a barrier, forces bounded output, saves actual usage, samples whole-device memory, and checks that output-stream intervals overlap while the running-request gauge reaches two. Separate `long-quality` tests check natural completion and retrieval of early, middle, and late values.

Two successful HTTP responses alone establish neither concurrent active KV residency nor simultaneous decoding. An interval from the first to last output can contain a pause or preemption. A maximum running gauge observed elsewhere in the test may be unrelated to the overlapping output interval.

`work/bench-expanded/capacity_evidence.py` audits saved artifacts with a stricter sampled gate: at least one running-request sample must show both requests running **inside** their output interval intersection, and the available preemption counters must show zero increments. Missing counters and resets are unverified. This is stronger evidence, but a scheduler trace is preferable if pauses, swapping, or counter semantics remain ambiguous. A prefill task can also count as running; retain the actual timing data rather than calling the gauge a direct measurement of simultaneous decode kernels.

```bash
python work/bench-expanded/capacity_evidence.py /path/to/completed-capacity-run
```

The analyzer writes a new `capacity-evidence.json` once and does not contact the server. It preserves the original harness outcome. Passing its sampled gate does not convert sampled memory into an allocation-level upper bound.

## Staged plan when cold prefill serializes progress

1. **Start with the cold synchronized pair.** Establish cache state on the isolated candidate before measuring; a new output directory does not make a server cold. Use 2048 or 4096 reserved output tokens, distinct prompts, and the existing memory guard. Keep actual server prompt/completion usage and preemption counters. A 4096-token reserve targets a 126944-token prompt before tokenizer fitting, leaving 32 tokens of additional margin.
2. **If the first request finishes before the second finishes prefilling, record an inconclusive overlap result.** This alone does not prove insufficient memory; it may reflect the prefill scheduler and long-context prefill/decode cost ratio. Try one bounded larger output reserve if justified, preserving the 131072 total. An 8192 reserve reduces prompt length to about 122848, so report that difference; it is not identical to a 129K-prompt workload.
3. **Test independent warm prefixes separately.** Prefill archive A with a one-token completion, then archive B with a one-token completion. Re-submit the same A and B prompts simultaneously with the full output reserve. The archives are unrelated to each other; reusing A's own cached prefix is different from sharing one common prefix between A and B. This can reduce the prefill-start imbalance while still requiring both distinct long contexts during active generation.
4. **Verify rather than assume warming.** Sequential warming can evict A while loading B. Capture server-reported cached-token usage/hit counters if available. Without hit evidence label the run `prewarm_attempt`, not a confirmed warm-cache result. No overlap after this attempt still needs interpretation; do not repeat indefinitely or relax memory constraints.
5. **Require actual active evidence and quality.** Both requests must complete their bounded output reserve; prompt-plus-output usage must remain within each window; correlated running samples and preemption evidence must support overlap; memory must remain below 70,000,000,000 bytes under the primary's guard. Follow with natural-completion long-context retrieval/reasoning and functional schema/tool checks at the same configuration. Forced continuation is a capacity stress and is not a useful-answer quality test.

The optional `staged_capacity.py` wrapper implements step 3 using the unchanged harness. It regenerates exactly the same two seeded archives for prewarming and the concurrent test, preserves warm and active telemetry separately, hashes all harness Python files, and applies the stricter saved-artifact audit. It stops if prewarming fails, lacks GPU-memory samples, or exceeds budget. It does not alter server configuration, flush caches, terminate servers, retry, or enforce a hard GPU allocation cap. The primary must run its memory watcher and cancel unsafe experiments.

```bash
python work/bench-expanded/staged_capacity.py \
  --base-url http://127.0.0.1:8001 --model ripple \
  --tokenizer /path/to/already-downloaded/tokenizer \
  --prewarm --concurrency 2 --context-tokens 131072 --max-tokens 4096 \
  --memory-limit-bytes 70000000000 --timeout 3600 \
  --label candidate-independent-prewarm \
  --output /path/to/new-staged-capacity-directory
```

Use verified model/tokenizer paths. The deadline takes priority over the example timeout. These long-context requests are expensive and must be serialized with other experiments on the single device.

## Boundaries on claims

- A warm-prefix capacity pass is a valid cache-conditioned result; it does not establish cold-request latency or sustained cold-arrival concurrency. Publish cold and warm results separately.
- A 131072-token total window includes reserved generation, not a 131072-token prompt plus extra output. Record both actual counts for each request.
- Near-limit windows with output reserve support capacity testing. They do not show both requests reached their maximum sequence lengths at the same instant. If that stronger claim matters, obtain cumulative per-request token-progress or scheduler/block occupancy evidence from the pinned server rather than counting SSE chunks.
- Include target/draft KV, graph pools, activations, runtime, and all other allocations in whole-device monitoring. Sampler resolution and memory-unit conversion must remain explicit.
- A pass on the 96 GB GPU under the numerical budget is not a measured performance or reliability result for the eventual 72 GB GPU.
