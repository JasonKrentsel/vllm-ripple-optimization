# Profile 017: defer the KV-only plugin for short C1 decode

**The five FP8 context-QKV projections and their removable preparation occupy
0.66468% of the measured decode cycle. Defer the plugin GPU trial for this workload
and prioritize the ongoing long-prefill experiments.** Even eliminating this
entire recorded scope would yield only an optimistic 0.669% speedup; the proposed
implementation still has to execute a replacement GEMM and quantizer. This is a
profiling decision, not a claim that the plugin cannot help other shapes.

The capture is single-stream, short-context natural schedule reasoning, after
512 output tokens, with 7 speculative tokens/8 verification positions. It records
16 target and 16 draft graph launches. The analysis uses the 15 complete cycles
from the first target graph's GPU start to the last target graph's GPU start:
**599.911892ms**, or **39.994126ms per cycle**. Every selected event is clipped to
this same window;16 launches' work is never divided by 15 cycles' wall time.

## Measured opportunity

| Source-attributed scope | Mean kernel work per complete cycle | Fraction of cycle |
|---|---:|---:|
|Five context full-QKV FP8 GEMMs|251.906µs|0.62986%|
|Their five dynamic activation quantizers|11.631µs|0.02908%|
|Stack/cat copy eliminated by dedicated projection|2.295µs|0.00574%|
|**Total proposed replacement scope**|**265.833µs**|**0.66468%**|
|Auxiliary FC and quantizer, excluded|101.867µs|0.25470%|
|Context norms, RoPE/NoPE, transpose and KV stores, excluded|16.410µs|0.04103%|

Selected kernels all execute on stream 468 without mutual overlap, so their
clipped duration sum and union are both **3.987493ms**. Including all internal
gaps from the first selected quantizer through the stack/cat gives **4.020805ms**,
or 0.67023% of the window. This deliberately generous envelope upper bound still
limits total elimination to **1.006748×**. The actual candidate cannot delete the
entire scope. Assuming, rather than measuring, a sixfold speedup of all selected
work would imply **1.005570×** overall. A sixfold MAC reduction is not a sixfold
kernel-runtime guarantee, and none of these bounds is a measured output-TPS gain.
These scope bounds hold accepted tokens per cycle and other work fixed. They are
not universal output-TPS bounds if floating-point differences alter draft
acceptance or outputs; such a change would require separate runtime evidence.

Visible kernel/copy/memset interval union covers 591.097562ms of the window
(98.531%). This measures recorded activity coverage, not occupancy or hardware
utilization. Do not add CPU synchronization API time, graph envelopes and kernel
durations together. Do not turn this node-instrumented diagnostic into a clean
throughput ranking.

## Why these events are context projection

Graph roles were identified afresh. They happen to reuse 977 and 983 in this
recording, but the analysis does not assume 008's IDs. Target 977 has all 16 host
launches inside `execute_context_0(0)_generation_1(8)`,80 attention calls and
160 NVFP4/240 FP8 GEMMs per launch. Draft 983 has five attention calls,36 FP8
linear kernels and the DFlash 2 conv/selector sequence per launch. It has 145 kernel
events per launch; target has 1185. Counts repeat in all 16 launches.

The first draft launch's zero-based sequence is:

| Ordinals | Observed events | Attribution |
|---:|---|---|
|0–1|FP8 activation quantizer then GEMM|Auxiliary-hidden-state FC; excluded|
|2|RMSNorm|Context hidden normalization|
|3/4,5/6,7/8,9/10,11/12|Five quantizer/GEMM pairs|Five full context-QKV projections|
|13|`CatArrayBatchedCopy`|Stack materialization|
|14–17|Copy, grouped RMSNorm, copy and rotary|Context transpose/norm/RoPE/NoPE|
|18–22|Five consecutive BF16 KV-store kernels|One context store per draft layer|
|23 onward|Conv preparation, QKV, attention, O, MLP and conv finish|Draft query path|

Each selected node has 16 occurrences. Context GEMM node IDs in this capture are
4221952851973,4221952851975,4221952851977,4221952851979,4221952851981. Their complete
names are identical, and that same name also appears later for query QKV. Thus
kernel-name grouping alone would overattribute the proposed change. The earlier
FC and ten decoder convolution-coefficient linears are also FP8; “all FP8 draft
kernels” is not the relevant scope.

The operation attribution is **source-and-order inference**, supported by the
pinned DFlash sequence and repeated landmarks. SQLite has graph/node/launch IDs,
times, names, grid/block and stream IDs; it has no tensor M/N/K arguments and no
per-module NVTX ranges. `[8,5120]×[5120,12288]` is the source-derived expected
context-QKV shape, not independently recorded shape telemetry. The candidate
would replace five such calls with one `[8,5120]×[5120,10240]` call while retaining
the rest. The module-class/layout/numeric gates remain required if it is tried.

For orientation, mean observed target/draft graph envelopes are 34.944388ms and
4.116263ms. The older BF16 draft 008 envelope was 6.452ms, but this comparison is
diagnostic only; clean 016/015 benchmarks establish any throughput benefit.
The old BF16 fused-context 71.65µs event was not used as 017's cost or upper bound.

## Limits and next decision

This sample says little about large-M prefill or concurrent long-context decode.
There is no new long-prefill trace here. Preserve the candidate package for a
future measured large-M bottleneck; do not add a trial now merely because the
source optimization is valid. The current optimistic short-decode benefit is
under 0.7%, leaving little room after replacement cost and experimental variance.

The export retains incomplete-NVTX/CUDA-event warnings at profiling activation;
other subprocesses report no CUDA/NVTX activity. The worker nevertheless has
complete repeated source-consistent counts, and the interior window excludes the
initial activation tail and final partial cycle. This reduces edge sensitivity
without proving that collection is complete. Tool provenance also remains
CLI2026.1 versus SQLite product 2025.6.3.0/schema 3.24.8, exported 03:48:27UTC.

## Reproduce and inspect

Raw SQLite SHA256:
`448346a47977d9b16e68cad7d24285f0801c05967eaa26045ae48a2257caf25b`.
The raw report/SQLite remain external artifacts under
`outputs/profiler-artifacts/profile017/profiles/`; no binaries are committed here.

1. Run the adjacent research `fp8-profile-attribution-v001/inventory.py` against
   the SQLite with `--existing-analyzer fp8-profile017/baseline_trace_helpers.py`
   and `--output <scratch>/inventory.json` using the workspace's isolated `uv`
   Python environment. The copied helper is byte-identical to the earlier
   analyzer, SHA`0e192b6e4caae89241664d199254160001be107699c262145e4b9ddcc59c354f`.
   Its hard-coded categorization and `analyze()` are **not invoked**; only `stats`,
   interval union and duration functions are reused.
2. Run `python -B analyze017.py <SQLite> <scratch>/inventory.json --output
   <scratch>/attribution.json`. The script requires this exact SQLite hash,
   discovers graph roles, checks the repeated source-consistent sequence and
   computes clipped sums/unions/envelopes. It refuses another capture rather
   than applying 017's node selection to different data.
3. Compare with committed `attribution.json`. Absolute input paths are not needed
   for the arithmetic. `MANIFEST.json` records input/source/script hashes and the
   local validation. The analyst made no remote or GPU changes.

Pinned sources: [context projection](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L691),
[auxiliary FC](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L518),
[graph preparation](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/speculator.py#L198),
[DFlash 2 linears](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash2.py#L169).
