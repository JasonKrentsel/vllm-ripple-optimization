# vLLM DFlash profile: where the decode time goes

**First backend trial: `flashinfer_b12x` for NVFP4 MLP GEMMs.** In the node trace, those two GEMMs per target layer account for 48.30% of recorded kernel duration. Target FP8 attention projections contribute 24.50%. Target attention itself contributes 4.11% in this short-context, single-stream sample. Longer speculation is a separate promising trial because target verification dominates each iteration; it must increase accepted output per iteration enough to cover any extra work.

The traces diagnose this workload, not a universal engine ranking or unprofiled TPS result. They do not represent two concurrent 128K requests. Both use the current SM120 GPU, the pinned mixed Red Hat target, BF16 DFlash2 draft and seven speculative tokens. NVTX reports `execute_context_0(0)_generation_1(8)`: one decoding request with eight verification positions. The workload controller starts profiling after at least 512 cumulative output tokens. The parent reports both generations completed with the same 5226 output tokens; the profiler artifacts alone are not an answer-quality oracle.

## Interval-union result

For comparable interior windows, measure from the first target graph's GPU start to the last target graph's GPU start. This gives 63 complete target-start cycles in graph 007 and 15 in node 008, excluding initial capture activation and the final incomplete cycle. Intervals from all observed streams on GPU 0 are merged before measuring duration. Adjacencies and overlaps count once. CPU runtime APIs and synchronization records are excluded from GPU activity intervals.

| Measurement | Graph 007 | Node 008 |
|---|---:|---:|
| Complete-cycle window |2659.583 ms|634.147 ms|
| Actual visible kernel/copy/memset union |55.236 ms; graph nodes hidden|**625.609 ms**|
| Graph envelopes plus visible activity union |**2656.671 ms**|Not applicable; node events are visible|
| Fraction covered |99.891% envelope coverage|**98.654% recorded activity coverage**|
| No-recorded-activity gaps |2.912 ms, 0.109%|**8.538 ms, 1.346%**|
| Largest interior gap |3.584 µs|4.352 µs|

Graph envelopes contain unobserved internal gaps; their union is an upper bound on active-kernel/copy coverage, **not exact GPU busy time**. Node-mode union is the observed kernel/copy/memset execution coverage, not SM occupancy, compute utilization, memory-bandwidth saturation, or a guarantee that all hardware is busy. Do not add graph envelopes to their node durations.

As a cross-check, across the full first-to-last-activity node window, raw kernel durations sum to 667.165 ms but their union is 666.622 ms: overlap would overcount 0.543 ms. Including copies/memsets gives 667.262 ms over 690.280 ms. The larger full-window gaps mostly occur before the first target graph while capture starts; use the interior window for steady decode diagnosis.

## Two graph roles and the work between them

Graph 007 has 64 launches of each graph. The major graph's host launch is inside the target execution NVTX range in all 64 cases; the minor graph's launch is outside those ranges. Node 008 confirms the major graph through 80 target layers per iteration: two NVFP4 GEMMs, three FP8 GEMMs and one attention invocation per layer. The minor graph contains the BF16 draft/selector work. IDs are local to these reports: graph-mode graph IDs 976/982 have executable IDs 977/983; node events label those executions with graph IDs 977/983.

| Component | Graph 007 mean envelope | Node 008 mean first-to-last-node envelope |
|---|---:|---:|
| Target verification backbone |34.831 ms|34.892 ms|
| DFlash2 draft and selector graph |6.461 ms|6.452 ms|

The envelope agreement supports the role mapping, but does not prove node instrumentation is overhead-free. Graph-mode median space between target end and draft start is 739 µs; draft end to the next target start is 182 µs. Most of that time contains standalone GPU work: the output projection, sampling/rejection and bookkeeping. It is not all a host scheduling gap. The identifiable standalone `nvjet_sm120_tst_mma_32x16x128...` GEMM takes about 681 µs per iteration and is **consistent with the target LM-head projection**, which is called outside the captured backbone; opaque kernel naming prevents calling this a proved source-symbol attribution.

The graph trace's CUDA API summary shows 1357 ms in `cudaEventSynchronize`, but that CPU wait overlaps queued GPU work. Median GPU start minus host graph-launch API end is 32.2 ms for the target and 64.5 ms for the draft. The host has submitted work ahead of execution; these are queue residence times, not launch overhead. A large synchronization API percentage is not evidence that the model is CPU-bound. CPU sampling was disabled, so this trace cannot attribute host work to Python/native stacks.

## Node 008 kernel attribution

This table uses summed kernel durations for family attribution over 16 iterations, not GPU-active union or a TPS denominator. Categories are mutually exclusive by event, but events on different streams can overlap slightly. The actual union is reported above.

| Category | Duration | Kernel-duration share | Evidence/limit |
|---|---:|---:|---|
| Target NVFP4 MLP GEMMs |322.256 ms|**48.30%**|2560 CUTLASS SM120 block-scaled GEMMs with `float_e2m1_t`; 1280 instances of each main shape|
| Target FP8 attention projections |163.441 ms|**24.50%**|3840 CUTLASS SM120 `float_e4m3_t` GEMMs =3 × 80 × 16|
| Draft BF16 GEMMs and split-K reductions |98.940 ms|14.83%|Draft-graph `nvjet_*`/cuBLAS kernels; BF16 ownership inferred from pinned draft configuration, not opaque `nvjet` names alone|
| Target attention |27.410 ms|4.11%|1280 `kernel_mha` events =80 × 16; 1024 sliding plus 256 full-layer instances|
| Target other fused/norm/elementwise or unresolved |20.681 ms|3.10%|Preserved as a broad category rather than attributing fused pieces to individual operations|
| Target NVFP4 quantization, standalone or fused |12.529 ms|1.88%|`cvt_fp16_to_fp4` and `scaled_fp4_quant` names; fused kernels also do other work|
| Outside-graph GEMM, probable target LM head |10.894 ms|1.63%|16 opaque `nvjet` events, one per iteration|
| Target KV stores |4.109 ms|0.62%|`reshape_and_cache_flash_kernel` with FP8 cache type|
| Outside-graph other |3.075 ms|0.46%|Sampling, rejection, input preparation and elementwise work|
| Draft attention |1.793 ms|0.27%|80 BF16 FlashAttention kernels =5 × 16|
| Draft other or unresolved |1.388 ms|0.21%|Kept separate|
| Identifiable selector subset |0.649 ms|0.10%|Grouped-convolution and radix-top-k kernels only; **not total selector cost**|

The two NVFP4 target kernels contribute 210.270 ms and 111.986 ms respectively, about 164.3 µs and 87.5 µs per invocation. They are the concrete shapes to verify in a B12x smoke trace. The FP8 projection family averages 42.56 µs but mixes different projection shapes; its median is 40.29 µs. Do not tune one average GEMM shape as if it represents all three projections.

The Red Hat format and source make the target classification strong: [pinned checkpoint config](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json) retains mixed FP8 attention/NVFP4 MLP weights; [RicursiveMLP](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive.py#L46) uses merged gate/up and down projections; [RicursiveAttention](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive.py#L117) uses Q/K/gate, V and output projections. Draft ownership follows [speculator graph setup](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/model_runner.py#L822). Selector work can be folded into generic GEMMs or fused kernels; this report does not claim a complete selector/backbone split.

## Next experiments, in priority order

1. **NVFP4 backend trial:** change only `linear_backend_per_quant.nvfp4_w4a4` to the source-audited `flashinfer_b12x` option. Preserve FP8 attention, draft precision, context, concurrency and graph settings. Verify actual kernel dispatch, unchanged feature/quality behavior, two-context capacity and whole-device peak. Then compare clean unprofiled output TPS on the same naturally completing reasoning/code/general tasks. This attacks the largest recorded family; a supported plugin alone is not a speed result.
2. **DFlash 15 with graph coverage:** verify target/draft capture coverage for the larger verification batch and measure accepted output tokens per iteration, output TPS and correctness. The target pass dominates, so amortization has a plausible payoff. Draft/selector work, target shape efficiency and acceptance may change. Do not combine this with the backend change until each has a measured result.
3. **FP8 projection backend/shape tuning:** target this next if a supported exact-pin alternative exists and traces still show the 24.5% family. Confirm numerical behavior and checkpoint compatibility. This is an implementation-specific opportunity, not permission to change quantization or invent an unsupported flag.
4. **Attention/cache-layout tuning:** lower priority for this short-context sample. Re-profile long-context decode and concurrency 2 before concluding attention has low value there; full-attention cost can grow substantially with retained context. Preserve target and draft KV allocation constraints.

Do not spend the next experiment on broad host-loop changes solely because CUDA synchronization dominates the API summary. This sample shows tiny gaps and substantial GPU kernels already queued.

## Provenance, warnings and replay

- Launcher metadata says Nsight Systems 2026.1.0.0; both SQLite exports record product 2025.6.3.0/schema 3.24.8. Stats scripts are under the bundled `/opt/nvidia/nsight-compute/2026.1.0/host/target-linux-x64/reports/` path. Preserve all three observations; do not silently normalize their version labels.
- The worker has “Not all CUDA events might have been collected” and incomplete-NVTX warnings at capture activation. Other child processes report no CUDA events. The analyzed worker nonetheless has 64/64 graph launches in 007 and 16/16 in 008, with complete repeated node counts. Interior windows avoid activation edges, but those warnings remain a limitation.
- Raw inputs remain `work/profile-vllm-dflash-{graph-007,node-008}.{nsys-rep,sqlite}` plus launcher JSON/log and stats CSVs. Original Nsight reports are retained, so tables can be re-exported with a verified tool version.
- Detailed intervals, raw kernel names, category rules, diagnostics and SQLite metadata: [PROFILE-GRAPH-007.json](PROFILE-GRAPH-007.json), [PROFILE-NODE-008.json](PROFILE-NODE-008.json). Input and script hashes: [profile-analysis-manifest.json](profile-analysis-manifest.json).
- CPU analyzer: `work/reference-build/profile-analysis/analyze_trace.py`. It opens SQLite with `mode=ro`; no remote calls, engine changes or GPU work. Replay with `python analyze_trace.py INPUT.sqlite --output RESULT.json`. The graph-role/category mapping is deliberately specific to these captures; review it before using the script on another model or new graph IDs.
