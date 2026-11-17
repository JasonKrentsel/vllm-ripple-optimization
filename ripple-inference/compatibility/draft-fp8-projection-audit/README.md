# Draft FP8 context projection: bounded source audit

**Verdict: technically feasible as a small draft-only derived projection; not yet a launch-ready or runtime-validated optimization.** The existing dedicated context-projection hook accepts a tensor-returning module, so no target model port or attention rewrite is needed. First obtain a node profile of draft-FP8 run012 (or a byte-equivalent control). The existing BF16 profile does not isolate this new FP8 fallback. Prioritize the scheduled broad speed matrix and SGLang compile trial ahead of integrating this research candidate.

## Exact evidence and scope

vLLM commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`; draft checkpoint `ricursiveAI/Ripple-65B-Preview-DFlash2` at `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`. Run012 uses draft `quantization:fp8_per_channel`, width7, BF16 draft KV; target remains the original Red Hat mixed NVFP4/FP8 checkpoint and FP8 target KV. This audit does not change either checkpoint, target inference, sampler, verifier, draft KV, candidate selector, context normalization, NoPE/RoPE, or cache storage.

The [raw-weight predicate](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L117) rejects quantized linears. [Buffer construction](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L550) therefore leaves the raw fused matrix absent. The existing dedicated combined projection is built specifically for MXFP8; [runtime fallback](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L691) invokes each full QKV projection, slices away Q, then stacks K/V. The same function already supports `_context_kv_proj(normalized_context_states)` returning the desired flattened tensor.

[Online PTPC postprocessing](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/quantization/online/fp8.py#L422) stores transposed FP8 weights `[K,N]` and per-output-channel scales `[N,1]`, with dynamic per-token activation scaling. [CUTLASS](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/cutlass.py#L153) consumes column-major weights, tracks its own logical output width, and only pads nonmultiples of16. [Its base class](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/ScaledMMLinearKernel.py#L122) performs the activation quantization and dispatch. A newly configured kernel is required: blindly reusing the old QKV kernel retains the wrong logical width.

## Minimal transformation and correctness conditions

For each of five layers, select KV **columns** of the already transposed FP8 weight: `weight[:,10240:]`. Concatenate in layer order, preserving the per-layer `[K,V]` order, to obtain column-major `[5120,10240]`. Concatenate `weight_scale[10240:]` to `[10240,1]`. Copy FP8 bytes and FP32 scales directly; do not dequantize or quantize again. Reuse the existing CUTLASS class and activation-scale convention with logical `(N,K)=(10240,5120)`. All five projections receive the same normalized context, so one per-token activation quantization replaces five identical quantizations.

The included `projection_core_candidate.py` only constructs this module. It has no automatic registration or patching and does nothing on import. It refuses non-Ripple draft, TP>1, different shapes/dtypes/layouts, non-PTPC/CUTLASS methods, static activation scales, bias, and batch-invariant mode. It requires ordinary quantization postprocessing to have finished. It does not change the default path. Integration must be reviewed separately at the model's post-load boundary, before compilation/capture; the source model hook builds the existing buffers at `qwen3_dflash.py:1043`. No full server launcher is supplied because exact loader ordering, reload/offload interactions, and runtime equivalence have not been tested here.

Only single-load, resident weights are in scope. A weight reload would stale the copied projection; offload/LoRA/distributed/preprocessed checkpoint lifecycle support is not established. Preserve the original QKV modules because ordinary draft query forward still needs them. Do not enable the MXFP8 checkpoint loader for online PTPC. Preserve the Ripple [NoPE restoration](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive_dflash2.py#L38) and all K-normalization/cache-writing code unchanged.

The mathematical products use identical quantized weights/scales and activation quantization. Different output width can select a different CUTLASS tile/accumulation path, so bitwise equality is **not promised**. Validate numerics, draft proposals/acceptance, and task outcomes. The verifier and target precision remain unchanged, but identical sampled text is not guaranteed by this source transformation.

## Work and memory affected

| Context projection | Existing FP8 fallback | Proposed derived projection |
|---|---:|---:|
| GEMMs per context update |5|1|
| Per-layer output width |12288 full QKV|2048 KV only, concatenated across layers|
| Total output columns |61440|10240|
| Matrix K |5120|5120|
| FP8 weight bytes read logically |314,572,800|52,428,800|
| Persistent extra derived allocation |0|52,428,800 weight +40,960 scale bytes|

This is a sixfold reduction in **this projection's MAC count**, not a forecast of sixfold draft or output speed. The [captured context row count](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/speculator.py#L427) is requests × (speculative tokens+1): M8/M16 for current c1/c2 width7. Prefill context also flows here, in slices up to the1024-token batch budget; under FULL graph replay the prefix is captured and excess rows are precomputed before replay. Draft query QKV projections, MLPs and convolution projections remain unchanged. The new50MiB derived matrix competes for the70,000,000,000-byte total ceiling; profiler and graph/temporary allocation peaks also count.

## Worth implementing and bounded validation

Run012's correct schedule reasoning speed was97.121 TPS versus93.241 for baseline005 (~4.16%); these are individual runs, not a general ranking. The earlier baseline profile grouped all draft BF16 GEMMs at14.8% of GPU kernel time. It does **not** quantify full-QKV context overhead introduced by online FP8. Profile a matching FP8 control and distinguish context GEMMs (five N12288,K5120 calls on the same normalized context) from ordinary draft query QKV with the same shape. Use graph node sequence/parent range, not shape alone. Count five activation quantizations and the stack/layout work. If its measured critical-path share is f, ideal removal of five-sixths of this component would bound ideal speedup by `1/(1-5*f/6)` before launch/cache/acceptance effects. This is a planning bound, not measured acceleration.

If the profile warrants a trial: freeze control/candidate exact input bytes, hook version and environment; build after load and before capture; compare normalized-context projection outputs at M1,8,16,1024 and a nonaligned M17 against the original five-QKV sliced reference. Include real captured hidden states as well as bounded synthetic states, zero and outlier rows. Record exact FP8 weight/scale equality after slicing and output max/RMS relative error; evaluate NoPE layer4 and stored KV against the ordinary path. Do not pick an arbitrary tolerance after seeing the errors. Then capture/replay M8/M16, run the required streaming/schema/tool/reasoning checks, matched c1/c2 output-speed matrix, acceptance counters, and two independent near128K requests under the existing guard. Only runtime measurements can justify adoption.

Local validation here is syntax/source/shape bookkeeping only. No Torch import, tensor arithmetic, environment installation, remote call or GPU execution was performed. `source-manifest.json` pins local evidence bytes and upstream links. `local-validation.json` records the limited CPU checks.
