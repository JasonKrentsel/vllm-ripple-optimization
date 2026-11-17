# Long-context reasoning profile plan

**Question:** after selecting the fastest qualified short-context configuration, does retained context shift enough time into target or draft attention to change the next optimization? Existing graph007/node008 evidence is short-context, single-stream decode: NVFP4 MLP 48.30%, FP8 projections 24.50%, target attention 4.11% of summed kernel duration. Those percentages do not answer the long-context question.

This is a source-supported plan only. No new workload, server, profiler or GPU operation was launched.

## Freeze the workload and preserve useful reasoning

Use the naturally completing v2 six-job scheduling or six-by-six assignment problem with its independent CPU oracle. Prepare a new versioned context-length series using the same problem, sampler, template settings and output budget. Reuse the existing long-quality fixture's whole-record construction and exact chat-template token counting, but keep it separate from its retrieval-only correctness test. Put relevant scheduling/cost facts in clearly labeled records across the document and ask the same precise final question. Retain irrelevant records as realistic long-context load; do not request repeated output, padded reasoning or a minimum answer length.

Start with matched short, 32K and near-limit contexts. Preserve each prepared message payload, tokenizer/template hash, oracle hash and expected answer. Raw prompt lengths must come from the actual chat template, not character counts. A near-limit **131,072-token total** request with a 16,384-token natural output reserve permits at most 114,688 prompt tokens; with a 128-token margin, target **114,560 prompt tokens**. A 128,992-token prompt plus 16K output cannot fit. If using the existing 8192-token output reserve instead, the whole-record fixture targets 122,752 prompt tokens. Keep reserve constant across the context-length comparison.

At 512 generated tokens, the first recipe profiles roughly 115K retained tokens. A later capture at 8192 generated tokens approaches 123K retained tokens only if natural reasoning actually continues that long. Record observed prompt tokens, output counter at profile start/end, finish reason and oracle result; never label a fixed prefix length as the entire live context. If reasoning ends before the trigger, mark that capture unavailable and use another naturally completing case. A capped output is inconclusive, not a quality pass.

The existing `work/long-quality-v2/quality_fixtures.py` demonstrates complete-record fitting, marker preservation and `clear_thinking:false`; its `probe.py` checks prompt+output budget and distinguishes length exhaustion from correct natural completion. Existing `work/profile-tools/profile_workload.py` can drive one prepared generation and trigger a bounded profile after 512 cumulative tokens. A later-token or simultaneous-request controller would be a separately reviewed extension; do not assume that capability exists now.

## Profile sequence, under the owned memory guard

1. Freeze the current winning engine/configuration, target/draft pins, speculation width, KV dtypes, graph sizes and backend dispatch. Repeat a short reference capture if any of those changed since 007/008; comparing old DFlash 7 with new DFlash 15 would confound context and verification width.
2. On a separate profiling launch, retain the existing lifecycle `nsys -> serve_guarded.py -> actual engine`. Keep the 70,000,000,000-byte guard sampling through prefill, capture and cleanup. Use private authenticated control clients; vLLM's profile routes are loopback-only because this pin's ordinary API-key middleware does not protect them.
3. Warm the exact prefill/verification shapes, then capture one long-context, single-stream reasoning window. Start with graph mode 64 model iterations to check cadence, then node mode 16 iterations to identify kernels. If long kernels make those captures too expensive, reduce the bounded iteration count and record it; do not disable graphs in the performance configuration.
4. Repeat only the important short/long endpoint at concurrency 2 using distinct contexts with no shared-prefix dependency. Require both requests to be in reasoning at capture start and to advance during the trace. Their combined context must fit the already qualified allocator and whole-device guard. The one-generation controller needs explicit extension for this; primary owns that work and all live execution.
5. Use the exact current profiler API bodies from [PROFILING-PLAN.md](PROFILING-PLAN.md) and lifecycle handling from [PROFILING-LIFECYCLE.md](PROFILING-LIFECYCLE.md). Save launch config, start/stop responses, guard telemetry, raw stream, answer/oracle result, `.nsys-rep`, SQLite export and tool-version provenance. Check capture completeness and actual graph replay rather than assuming the requested count was collected.

Profile traffic is diagnostic only. Run clean, matched, unprofiled short/long/c2 cases for output TPS and reasoning-interior TPS. Profile start and trace overhead are never included in a ranking run.

## Why attention may grow, and what to measure

The target has 16 full-attention layers and 64 sliding layers with window 1024. The BF16 draft has one full-attention layer and four sliding layers with window 4096. Target attention uses FP8 KV, while draft KV remains BF16. The source chooses target sliding windows by layer type in [RicursiveAttention](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive.py#L154); the draft resolves its per-layer window in [qwen3_dflash.py](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L136). Check the effective runtime layer/config tuple rather than treating all 85 layers as full attention.

Increasing retained context expands the full-attention read/work domain; sliding layers remain bounded by their windows plus implementation batching/retention behavior. GEMM shapes are mainly set by active verification positions, so they need not grow proportionally with prefix length. Attention can consequently take a larger share. This is a source-based expectation, **not proof that it becomes the largest bottleneck**. XQA can reuse KV across verification queries; simple bytes-per-token multiplication is not a measured bandwidth or latency model. Draft/selector acceptance may also change with the task/context, affecting useful tokens per iteration.

For every captured interval record:

| Measure | Purpose |
|---|---|
| Target verify, draft+selector envelopes and actual replay counts | Locate which stage grows; keep selector combined if generic GEMMs cannot be attributed reliably |
| Target full versus sliding attention kernels, dtype/backend and launch shapes | Separate growing global attention from bounded sliding work; do not pool all `kernel_mha` shapes blindly |
| Draft global versus sliding attention | Check whether the BF16 full layer becomes material |
| NVFP4/FP8 GEMM family duration and instances | Confirm whether the previous dominant work still dominates |
| Union of kernels/copies/memsets, graph-envelope union separately | Avoid counting overlaps twice or treating envelopes as exact busy time |
| Complete target-start cycles and gaps, correlated host launches | Distinguish GPU work from missing submission or graph fallback; CUDA wait time is not additive GPU cost |
| Live context, emitted tokens and speculative counters | Relate iteration cost to useful output; whole-request acceptance cannot be assigned to a short reasoning window without phase-specific counters |
| Whole-device memory and allocator capacity | Reject a faster trace/configuration that breaks the 70 GB or two-context requirements |

Re-identify graph IDs and kernel families for every capture. The prior CPU analyzer hardcodes the observed 977/983 role mapping; inspect it before reuse. Node-mode kernel shares are diagnostic and may contain instrumentation overhead. Preserve unassigned/fused work and warning records rather than forcing every kernel into a neat stage.

## How the result changes the next trial

If NVFP4 GEMMs remain dominant, continue the source-supported B12x/backend or verification-width experiments. If target global attention becomes a large fraction, inspect the exact SM120 FlashInfer/XQA dispatch, supported page layout and long-context kernel shapes before choosing one bounded attention candidate. If draft global attention or selector work grows, compare speculation width using useful output TPS and actual acceptance. If c2 exposes eager execution or unsupported graph shapes, fix coverage before kernel development.

SM120 and SM100 are not interchangeable. This pin's FlashInfer XQA page constraints and backend choices are summarized in [THROUGHPUT-KNOBS.md](THROUGHPUT-KNOBS.md); a physical allocator group block of 128 tokens is not necessarily a kernel page of 128. Any winning backend or cache-layout change must repeat long-context correctness, two-context capacity, feature probes and unprofiled output-speed measurement on the actual destination hardware.
