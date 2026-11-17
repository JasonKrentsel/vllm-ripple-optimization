# Attributing FP8 draft context projection in profile017

Use **graph ownership, repeated node identity and the complete operation order**
to isolate context projection. A CUTLASS `float_e4m3_t` name identifies a kernel
family, not target/draft ownership or tensor dimensions. The current capture
does not provide M/N/K telemetry. The proposed attribution is a source-supported
inference checked against a repeated trace pattern, not a directly named module
measurement. Do not promote it to stronger evidence in a summary.

## What the archived captures actually contain

I opened the existing SQLite files read-only. Node008 has kernel start/end,
device/context/stream, `globalPid`, launch `correlationId`, names, grid/block,
`graphNodeId` and `graphId`. It has no tensor-shape/argument columns and no cuBLAS
API tracing tables. Its only NVTX labels are `CCCL` and
`execute_context_0(0)_generation_1(8)`. There are no per-layer or context-projection
NVTX ranges. `--trace=cuda,nvtx`, `--sample=none` and node-level CUDA graph tracing
are the existing capture configuration. CPU stack or Python-module attribution
cannot be recovered from this recording.

Graph007 supplies graph envelopes with hidden nodes. It cannot separate context
projection. Node008 supplies16 launches each of target graph977 (1185 kernel
events per launch) and draft graph983 (135). Target ownership is supported by the
host launch's enclosing target NVTX range plus80 layers ×3 FP8 projections,
×2 NVFP4 GEMMs and ×1 attention per iteration. The other repeated graph has five
draft-attention calls and DFlash2 conv/selector kernels. **Graph IDs are local to
the recording.** The existing `analyze_trace.py` hard-codes977/983, including its
complete-cycle window and category rules; do not run its categories unchanged on
017 and call the output correct.

`inventory.py` reuses that analyzer's tested `stats`, `union` and `duration`
functions, but deliberately does not invoke its fixed-ID attribution. It discovers
graph IDs, inventories raw families, records the first launch's ordered nodes and
all occurrences of each node, and includes schema/labels. It opens SQLite using
`mode=ro`, disables bytecode writes and makes no remote or GPU calls. It expects
one graph-bearing worker/GPU, so it refuses an accidental merged multi-worker
input. Its output for008 is `node008-inventory.json`.

Useful observed landmarks in **BF16 draft008**, zero-based first-launch ordinals:

| Ordinal | Observed kernel/event | Interpretation from pinned source/order |
|---:|---|---|
|0–1|Opaque GEMM plus split-K reduction|Auxiliary-hidden-state FC; keep separate|
|2|RMSNorm|Context hidden normalization|
|3|One opaque GEMM, mean71.65µs across16 occurrences|Fused BF16 context K/V projection|
|4|Copy|K/V reshape/transpose materialization|
|5|Grouped RMSNorm|Context K normalization|
|6–7|Copy then rotary embedding|NoPE handling and context RoPE|
|8–12|Five consecutive BF16 KV-store kernels|One context store per draft layer|
|13 onward|Norm, conv projection, grouped conv, QKV, attention, O/MLP work|Draft query path|

Graph983 node4221952851972 is ordinal3 in008. Its71.65µs is a measurement of an
opaque kernel that source/order associates with the old BF16 fused path. It is
**not** the measured cost or a bound on017's five FP8 full-QKV fallback calls.
Likewise008's14.83% draft-BF16-family share includes all draft GEMMs and reductions;
it is not the scope this plugin replaces.

## Source expectations for017

At exact vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`:

1. `DFlashSpeculator._prepare_graph_forward` combines auxiliary hidden states,
   prepares the anchor and calls `_precompute_context_kv` **before** the captured
   draft-query execution. `_num_graph_context_tokens` reserves one complete
   verification block per request: M=8 for this width7 C1 recording and M=16 atC2.
   These are source-derived expected shapes, not values read from kernel names.
2. The auxiliary `fc` uses `self.quant_config`. Thus017 can have an FP8 FC **before**
   the context projections. Do not label the first five FP8 kernels as context.
   The checkpoint selects five target layers, so its FC source shape is
   `[M,25600]×[25600,5120]`, distinct from each context QKV's
   `[M,5120]×[5120,12288]`.
3. PTPC online FP8 makes `_reads_raw_weights` false and does not create the MXFP8
   dedicated projection. `_project_context_kv_token_major` normalizes context once,
   then loops over five `qkv_proj` modules, calls each full projection and slices
   off Q. Expect five repeated FP8-QKV operations, with their dynamic activation
   quantization, followed by stacking/transpose, grouped K norm, RoPE/NoPE and
   the initial cluster of five context stores.
4. Later, each draft decoder layer still calls full QKV for **query** attention,
   followed by attention/O and MLP. DFlash2 also has two grouped-convolution
   coefficient projections per layer; those accept the same quant configuration.
   These ten projections are another FP8 source. The selector hidden projection
   explicitly uses `quant_config=None`. Do not use “all FP8 in the draft graph”
   or “all GEMMs before attention” as the optimization numerator.
5. The plugin changes only the five pre-store context QKV operations into one
   `[M,5120]×[5120,10240]` KV-only GEMM and one dynamic activation quantization.
   Aux FC, later query QKV, conv/MLP, target and sampling remain. Node IDs and
   kernel/grid selections can change between processes; compare semantic regions
   and counts, not literal IDs across separate captures.

A source sanity count is36 quantized linear invocations in the draft backbone
and context preparation: one FC +five context QKV +five layers ×six linears
(two conv coefficient projections, QKV, O, gate/up and down). It is a hypothesis
to check, **not a required raw kernel count**: kernel fusion, split-K, quantization
and selector/logit paths affect observed events. The plugin removes four of those
linear invocations, leaving32 for this source-defined subset. Prefer the clearly
bounded pre-store sequence over this whole-graph count.

## Minimal export and query procedure

The primary already has the pinned Nsight launcher and profiler-controlled
schedule workload. Do not add new instrumentation or lengthen the capture just
for this audit. After017 is stopped cleanly and the `.nsys-rep` is complete, use
the same stats pipeline as008, with unique output names. Existing008 stats logs
show this pipeline automatically creating the SQLite export:

```bash
nsys stats --report cuda_api_sum,cuda_gpu_kern_sum,cuda_gpu_trace \
  --format csv \
  --output /workspace/ripple-opt/profiles/profile-vllm-draft-fp8-node-017-stats \
  /workspace/ripple-opt/profiles/profile-vllm-draft-fp8-node-017.nsys-rep
```

Keep the raw report, generated SQLite, CSVs, diagnostics and tool version.
Do not overwrite earlier exports; an existing SQLite must match this exact report
and export epoch. Preserve the008 provenance discrepancy (CLI2026.1 versus
SQLite product2025.6.3/schema3.24.8) instead of assuming a single version label.

Once the files are archived locally, run the new inventory with the existing
analyzer. Use the workspace's isolated `uv` Python environment; shown argument
body only, with the actual downloaded017 path:

```text
python -B outputs/compatibility/fp8-profile-attribution-v001/inventory.py \
  work/profile-vllm-draft-fp8-node-017.sqlite \
  --existing-analyzer work/reference-build/profile-analysis/analyze_trace.py \
  --output outputs/compatibility/fp8-profile-attribution-v001/node017-inventory.json
```

`queries.sql` contains equivalent discovery, schema, per-launch order and selected
node-duration queries. Bind graph/correlation/node IDs from017, never from008.
Select the draft role using target NVTX/80-layer fingerprints and the five-layer
draft-attention/conv fingerprint together. Check that all captured complete
launches repeat the candidate context pattern. If trace warnings, incomplete
launches, overlapping streams or fusion make it ambiguous, report an unresolved
pre-store region/upper bound. Do not manufacture precise per-module attribution.

## Decide whether a trial is worth running

Report separately: five identified context-QKV kernel durations; their activation
quantization durations if distinctly identifiable; the full pre-store context
region; and the entire target-start-to-next-target-start cycle. Keep auxiliary FC
outside the proposed numerator. Sum of durations is useful for kernel work;
interval union/envelope is needed for wall-time opportunity. Never add CPU
synchronization API time to GPU duration, and do not sum graph envelopes and nodes.
The final SQL query selects the complete target-start cycle window. Clip selected
context intervals to that same window before forming a fraction; do not divide
16 launches' work by15 cycles' wall time.

For a source-and-trace-supported scope share f of the measured cycle, eliminating
the scope entirely is only an optimistic bound `1/(1-f)`. A sixfold MAC reduction
does not imply a sixfold kernel speedup; `1/(1-f+f/6)` is an illustrative assumption,
not a prediction. If that optimistic opportunity is below the practical repeat
noise or another measured knob's benefit, defer the plugin for short decode.
Do not infer long-prefill value from this short C1 trace; larger M changes the
balance, but a new profile should be justified by observed long-context results.
Only an unprofiled matched run establishes output-TPS improvement.

Sources: [DFlash context projection](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L691),
[DFlash graph preparation](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/speculator.py#L198),
[DFlash2 conv linears](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash2.py#L169),
[draft checkpoint config](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/config.json).
All source assertions above were inspected locally at the pinned source/archived
checkpoint; no new GPU or remote operation was performed for this report.
