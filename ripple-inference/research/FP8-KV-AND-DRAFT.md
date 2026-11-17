# Pinned vLLM FP8 KV and DFlash2 audit

Audited 2026-11-16. Scope: vLLM **`2deea9af98f5d26334fa98cde44df2db4a09ba72`**, Red Hat target **`b23d6f294102d2266a77f166bd0a35574579810b`**, matching DFlash2 draft **`35609b3be3dd08a822b3ba1257c1ea5dd6f87632`**, TP1/PP1 on SM120. These are source findings plus explicitly identified local runtime evidence. They do not establish long-context quality or two-request reliability by themselves.

## Findings to act on

- The current `fp8_e4m3` target KV path uses **static scalar K/V scales of 1.0**. The checkpoint does not provide calibrated KV scales. Attention projection weight scales are separate quantities.
- DFlash2 uses four 4096-token sliding layers and one full-context layer in BF16. There is **no automatic 16K cap on its full layer** in this vLLM implementation. Explicit draft `kv_cache_dtype: bfloat16` is necessary to avoid inheriting target FP8.
- The apparent memory contradiction is resolved: baseline002's **10.57 GiB** initial available-KV estimate becomes **8.62 GiB / 35,320 blocks after warmup**. Its reported 214,605-token capacity / 1.64× concurrency is consistent with the source calculation.
- At the same geometry and async scheduling, two 131,072-token requests require **43,144 KV blocks / 10.5332 GiB**, before any extra reserve. The ideal tensor payload, 9.375 GiB, is insufficient as an allocator budget.
- `gpu_memory_utilization` is not a hard whole-device cap. In this build the post-warmup Torch allocation limit can use physical memory beyond that setting. Continue whole-device peak monitoring against **70,000,000,000 bytes**.

## FP8 scale provenance

| Evidence | Exact source and consequence |
|---|---|
| Target format | [Pinned target config](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json) has `kv_cache_scheme: null`; mixed attention FP8 and MLP NVFP4 remains the intended weight format. |
| No checkpoint KV scale tensors | The [pinned tensor index](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/model.safetensors.index.json) contains 2,323 tensor names and no tensor ending in `q_scale`, `k_scale`, `v_scale`, `kv_scale`, or `prob_scale`. Its SHA256 is `4e3101cb49b0d6c41b06c9a5f16194e3687408d7da6a244b49ac2ded633d5e0f`. Projection `weight_scale` tensors are present; those do not calibrate post-projection, normalization/RoPE/value-residual KV activations. |
| Ripple selects the normal Attention quantization path | [`RicursiveAttention`, `ricursive.py:156`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive.py#L156) passes its cache and quantization configurations into `Attention`. [`CompressedTensorsConfig.get_quant_method`, line215](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/quantization/compressed_tensors/compressed_tensors.py#L215) selects `CompressedTensorsKVCacheMethod` for Attention. |
| Initialization | [`attention.py:159`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/attention/attention.py#L159) initializes Q/K/V/probability scales and host copies to 1.0. [`CompressedTensorsKVCacheMethod.create_weights`, line1160](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/quantization/compressed_tensors/compressed_tensors.py#L1160) initializes scalar K/V/Q scale parameters to ones when the scheme is absent. |
| After weight loading | [`process_weights_after_loading`, line1267](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/quantization/compressed_tensors/compressed_tensors.py#L1267) copies those parameters into device buffers and scalar host values. With no matching checkpoint tensors, these remain 1.0. This override bypasses the base method's missing-scale warning on the ordinary loading path; silence in the log does not demonstrate calibration. |

The installed `environment/serve-help.txt` does not expose `--calculate-kv-scales`. Do not add a historical flag from another vLLM release. A post-load inventory of all 80 target Attention layers' actual `_k_scale`/`_v_scale`, dtype and backend would close the remaining distinction between source-derived initialization and a runtime tensor inspection; this audit did not inspect live GPU tensors.

### Quality and alternative scale experiments

1. Validate the current static-one baseline on held-out long retrieval, long-context reasoning, code with executable checks, schema constraints and real tool loops. Measure correctness separately from draft acceptance and speed. Scales of 1.0 are not proof of failure, but loading and short smoke tests are not proof of quality.
2. For diagnosis, compare FP8 with a BF16-KV reference at matched shorter contexts that fit the memory ceiling. Keep the Red Hat target weights unchanged and hold prompt, sampling and speculation policy fixed. This diagnostic does not satisfy the final FP8/two-128K requirement by itself.
3. Calibrated static tensor/per-head scales are supported by the compressed-tensors path. The [pinned quantized-KV guide](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/docs/features/quantization/quantized_kvcache.md) routes calibration through LLM Compressor. Verify a Ripple-compatible export recipe before applying it; a Llama example is not evidence that an unchanged recipe handles Ripple. Preserve original weight bytes, calibration fixtures, resulting scale tensors and artifact hashes as a separate candidate.
4. This build also exposes `fp8_per_token_head`. [`TritonAttentionBackend`, line306](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/backends/triton_attn.py#L306) supports it; the [cache writer, line286](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/ops/triton_reshape_and_cache_flash.py#L286) computes per-token/per-head absmax scales at write time. At head dimension 128, two float32 scales add 8 bytes to 256 FP8 K/V payload bytes per head, **3.125% raw overhead**, before allocator/page effects. The [FlashInfer supported-dtype list, line634](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/backends/flashinfer.py#L634) does not include this mode. A dynamic-scale candidate therefore needs a compatible attention backend, such as `TRITON_ATTN`; it is not a free toggle on the present XQA path. Full Ripple + DFlash2 + SM120 compatibility, performance and quality remain unverified.

## DFlash2 retention and memory

The [pinned draft config](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/config.json) specifies five layers, eight KV heads, head dimension 128, BF16, four sliding layers with window 4096, one full layer without RoPE, five target hidden-state taps, and max-position metadata 131072. [`_resolve_layer_attention`, line136](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L136) applies `dflash_config.swa_window_size` or the model sliding window to sliding layers only. The full layer stays full. [`ricursive_dflash2.py`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive_dflash2.py) restores the NoPE behavior on that layer.

[`SpeculativeConfig.kv_cache_dtype`, line552](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/speculative.py#L552) otherwise inherits the target cache dtype; [`load_dflash_model`, line15](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/utils.py#L15) applies the override. A draft `max_model_len` setting is a sequence-bound/position-cache configuration, not a retention-window control. The [draft speculator config](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/speculator_config.py#L165) can extend RoPE cache capacity when RoPE is used only to size a cache; that does not establish quality beyond the checkpoint's horizon or shrink its global KV layer. Do not import a SGLang-specific bounded-draft recipe as an assumed vLLM default.

Memory beyond KV includes the draft weights, [fused context-KV projection buffers](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L550), intermediate projection activations, candidate scores/IDs, target hidden-state taps and CUDA graph pools. The [DFlash speculator](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/speculator.py#L59) stages chunk-sized hidden states and incrementally projects/stores context KV; it does not require retaining every full target hidden vector for the entire 128K history. Seven speculative tokens produce eight draft queries per request ([lookahead calculation](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/config.py#L56)).

The draft sampling default is [`greedy`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/speculative.py#L736). A full-vocabulary draft-logit cache is conditional on probabilistic draft sampling ([selection](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/speculator.py#L248), [allocation](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/draft_logits.py)); do not charge that cache as an unconditional default, or switch sampling modes without remeasuring memory and acceptance.

## Why baseline002 has only 1.64× allocator capacity

The lower bound for raw resident KV at a 131072-token history is:

```text
target/request = 2 × 8 × 128 × (16 × 131072 + 64 × 1024) bytes = 4.125 GiB
draft/request  = 2 × 8 × 128 × 2 × (131072 + 4 × 4096) bytes = 0.5625 GiB
two requests   = 9.375 GiB raw payload
```

That omits allocation granularity and in-flight prefill tokens. [`max_in_flight_tokens`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/vllm.py#L610) is `max_concurrent_batches × max_num_batched_tokens`; PP1 async scheduling permits two in-flight batches. At chunk2048, that is 4096 tokens. The [sliding manager's admission bound](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/single_type_kv_cache_manager.py#L1099) is:

```text
ceil(min(window - 1 + extra_retained_tokens + max_in_flight_tokens,
         max_model_len) / block_size) + 1
```

The extra block covers a window that begins partway through a block. DFlash's prefill lookahead is 1 through the [hidden-state drafter default](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/speculator_config.py#L133), so [additional retained tokens](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_planning.py#L1609) are 0 here. Full layers reserve `ceil(max_model_len / block_size)`.

Baseline002 logs 80 groups with block size 128 and five with block size 64. Those mixed FP8-target/BF16-draft pages each occupy 262144 bytes. The resulting reconstruction exactly reproduces the observed capacity:

| Group kind | Layer groups | Blocks per group per request | Total blocks/request |
|---|---:|---:|---:|
| Target full FP8, block128 |16|1024|16384|
| Target sliding1024 FP8, block128 |64|41|2624|
| Draft full BF16, block64 |1|2048|2048|
| Draft sliding4096 BF16, block64 |4|129|516|
| **Total** |||**21572**|

[`get_max_concurrency_for_kv_cache_config`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_utils.py#L1062) divides the shared pool's blocks by the **sum** of group requirements; [`get_kv_cache_capacity`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_utils.py#L1107) reports `int(concurrency × max_model_len)`. Group packing/padding and layout alignment are governed by [`kv_cache_planning.py`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_planning.py#L530). Recompute these after changing dtype, backend, block size, groups or chunking; do not reuse a single bytes/token ratio.

Actual local evidence: `outputs/ripple-inference/results/baseline-vllm-dflash-fp8kv-002/server.log`, lines74–107:

```text
Initial available KV:            10.57 GiB              (provisional)
After warmup committed pool:     35,320 × 262144 bytes = 8.623046875 GiB
Calculated concurrency:         35,320 / 21,572 = 1.6373076
Reported capacity:              floor(1.6373076 × 131072) = 214,605 tokens
Two-request minimum pool:       43,144 × 262144 = 11,309,940,736 bytes
                               = 10.533203125 GiB
Additional pool over002:        7,824 × 262144 = 2,051,014,656 bytes
                               = 1.91015625 GiB
```

The [`measure_kv_cache_bytes` post-warmup pass](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L591) subtracts actual resident non-KV memory and reserves the larger of observed transient allocation and Torch reservation growth. CUDA graph/JIT/warmup effects therefore reduce the provisional pool. In 002 it reserves 1.02 GiB for transient activations/reservation growth. Use the final `Memory after warmup`, `Extended KV cache`, and maximum-concurrency lines, not the earlier `Available KV cache memory` line.

Reducing chunk 2048→1024 with async scheduling and otherwise identical geometry lowers the calculated requirement to 20420 blocks/request, or **9.970703125 GiB for two**, saving 0.5625 GiB. This is a candidate tradeoff, not a speed prediction; smaller chunks can increase prefill overhead. More utilization can instead enlarge the final pool, but must remain under the whole-device ceiling after real requests. Leave extra block headroom for reserved/null blocks and execution rather than targeting exact equality. A log showing at least 2.0× is a prerequisite, not proof of simultaneous near-limit success.

### The utilization setting does not enforce the user's ceiling

[`measure_kv_cache_blocks`, lines683–691](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L683) sizes Torch's later allocator limit from physical free memory after extending KV. Baseline002 logs a possible Torch reservation limit of 85.0 GiB even though utilization is 0.64. That is far above our 70 GB ceiling. Keep sampling total device usage throughout startup, prefill, speculative decode, schema/tool tests and mixed-length stress; reject any over-budget candidate. The post-smoke whole-device peak reported by the primary agent was 66,354,675,712 bytes, which is distinct from allocated model memory or the KV pool size.

## Revisit and validation handoff

- Exact source snapshots and SHA256 manifest: `work/reference-build/installed-vllm/manifest.json`. The broader reference guide used a different research HEAD; use this audit's commit when interpreting this installed wheel.
- Preserve baseline002 artifacts. Record any changed scale policy, attention backend, chunk size, graph shape and draft sampling mode as a new candidate.
- Log final pool blocks/capacity and whole-device memory together. Run two distinct near 131072 contexts with output space reserved and verify both advance concurrently without preemption or accidental prefix sharing.
- Preserve real speculative proposed/accepted/verified/step counts with explicit denominators. Measure correctness and end-to-end successful-task time alongside tokens/s. Only then classify the configuration as passed.

