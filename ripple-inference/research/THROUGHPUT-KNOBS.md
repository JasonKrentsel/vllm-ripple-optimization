# SM120 throughput candidates for the pinned Ripple deployments

**Optimize measured output tokens/second. Memory is a pass/fail constraint of 70,000,000,000 bytes, not a score.** Use available memory when it makes serving faster. Preserve the measured vLLM004 configuration. This document is a source audit and experiment menu; none of its proposed backend changes has been run by this research agent.

Exact sources: vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`; SGLang `0bcd822377da7b5718e674eaf9c870d349424dd1` (0.5.19); vendor Ripple adapter `6a2221d3a54e5b364249b7eeccc1d98807666c09`. The current environment freezes show vLLM with Torch2.14.0+cu132 / FlashInfer0.7.4 / cuDNN9.24.0.43, and SGLang with Torch2.13.0+cu130 / FlashInfer0.6.18 / cuDNN9.20.0.48. These are comparisons of deployable stacks, not experiments isolating only the scheduler implementation.

## Prioritized experiments

| Priority | Change | Source-supported reason | Required evidence |
|---|---|---|---|
| 1 | Complete SGLang graphs-enabled baseline with both requests admitted | Its DFlash path can capture the selector and sampling tail; an eager baseline can spend avoidable host time each step | Actual capture/replay, output t/s, feature checks, dual128K, peak bytes |
| 2 | SGLang split attention: FlashInfer prefill + TRTLLM MHA decode + explicit Triton draft, page64 | This selects the SM120 XQA decode implementation; the existing plain FlashInfer backend selects FA2 | Selected backend, fixed verify path, correct output, actual pools, no retraction, unprofiled t/s |
| 3 | vLLM NVFP4-only `flashinfer_b12x`, then native `b12x` as separate trials | Both have explicit SM12x implementations in the installed pin; baseline uses FlashInfer CUTLASS | Dispatch log and trace, numerics/features, decode and aggregate t/s |
| 4 | SGLang page64/128 and cuDNN NVFP4, each as separate changes | Supported configuration/API paths; smaller page tables or another GEMM may help at the observed shapes | Time share first; page capacity/quality and kernel execution must be checked |
| 5 | Draft width and, only if material, draft window sweeps | More accepted tokens per iteration can be offset by draft/verify cost | Accepted tokens per wall second, proposed/accepted/steps, quality, output t/s by workload |

This ordering is a hypothesis about economical tests, not a ranking of kernel speed. A trace may change it. Do not develop a new kernel before confirming a large avoidable time share.

## Graph coverage: establish what actually runs

SGLang [`DFlashWorkerV2.init_cuda_graphs`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/dflash_worker_v2.py#L465) initializes draft graphs when decode graphs are enabled. Its physical-free-memory check can disable draft graphs below1GB; that check does not enforce our70GB budget on a96GB GPU. The selector path can capture both greedy and sampling work and logs `DFLASH selector decode (greedy + sampling) folded into the draft cuda graph.` [`_maybe_build_draft_sampler`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/dflash_worker_v2.py#L497) documents eager fallbacks, including `SGLANG_DFLASH_EAGER_DRAFT_SAMPLER=1`, unsupported heads, or block size1. The source-level intended configuration is decode backend `full`, capture request counts1 and2, keeping the known prefill configuration fixed. Capture logs alone do not prove all real steps replay.

vLLM004 already resolved `FULL_AND_PIECEWISE`, decode capture request sizes `[1,2]`, and logged DFlash2 capture. Its [`init_cudagraph_manager`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/speculator.py#L149) selects FULL decode only when the draft attention supports uniform batches; otherwise the draft runs eagerly. PIECEWISE is not supported for DFlash. [`_generate_draft`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/speculator.py#L630) uses a fixed query count per request to select FULL replay. Inspect a short trace for target verify, draft forward, selector/logits and host gaps, rather than increasing capture sizes speculatively. Request counts and token counts are different configuration units.

## Attention and page size: the two engines dispatch differently

The installed SGLang [`FlashInferAttnBackend`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/flashinfer_backend.py#L309) sets both native prefill and decode backend strings to `fa2`. Its FP8 path enables tensor cores, but page64 or128 alone does not turn it into XQA. The [`page_size` default](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/arg_groups/overrides.py#L1377) is1 on this platform. Page64/128 may reduce page-table/metadata work, while increasing alignment waste and changing allocator behavior; neither is guaranteed faster.

SGLang's separate [`TRTLLMHAAttnBackend`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/trtllm_mha_backend.py#L233) selects XQA on SM120, using BF16 queries with FP8 KV. A configuration-only candidate is:

```text
--prefill-attention-backend flashinfer
--decode-attention-backend trtllm_mha
--speculative-draft-attention-backend triton
--page-size 64
```

Keep the existing explicit target/draft FP8 dtypes, model pins, DFlash block size and feature configuration. Read the final resolved configuration to prove the split survived launcher defaults. Do **not** replace it with global `--attention-backend trtllm_mha`: [`attention_hook.py`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/arg_groups/attention_hook.py#L141) explicitly rejects its SM120 FMHAv2 prefill path with FP8-E4M3 KV.

The [`page resolver`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/arg_groups/overrides.py#L1179) permits TRTLLM MHA pages16/32/64/128 and changes an unsupported page1 to64. The backend explicitly notes native XQA page128 support. Use page64 first, then128 as a separate trial. Chunked prefill must be divisible by page size. Target full/SWA allocator capacities and draft pool alignment must be re-read after every change; the page1 cap8225/10289 calculation does not transfer unchanged.

Fixed-length target verification is routed through the decode path with `q_len_per_req`. However, [`_assert_ragged_verify_supported`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/trtllm_mha_backend.py#L937) rejects compact ragged verification on SM120 XQA. Keep `SGLANG_RAGGED_VERIFY_MODE=static` (the source default), and verify no dynamic mode is inherited. The [`draft resolver`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/arg_groups/speculative_hook.py#L566) only permits TRTLLM MHA for all-sliding or explicitly causal DFlash drafts. Ripple's mixed noncausal draft should retain the explicit known Triton path rather than inherit target attention.

vLLM004 already logs `decode_backend=xqa`, FP8 KV, SM120. Its [`_kernel_block_sizes`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/backends/flashinfer.py#L595) advertises **16/32/64** on SM120; kernel pages128+ require SM100 GQA in this exact engine revision. An allocation block of128 in the hybrid cache is not an attention kernel page128. Do not port a SGLang page128 suggestion directly into vLLM.

## NVFP4 GEMM dispatch on the exact mixed Red Hat checkpoint

vLLM004 logs `CutlassFP8ScaledMMLinearKernel` for FP8 attention projection weights and `FlashInferCutlassNvFp4LinearKernel` for NVFP4. Its compressed-tensors NVFP4 scheme calls the shared NVFP4 kernel selector; this is not limited to ModelOpt checkpoints. Use the [`per-quant override`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/kernel.py#L446), keeping the FP8 projection backend fixed:

```text
--kernel-config '{"linear_backend_per_quant":{"nvfp4_w4a4":"flashinfer_b12x"}}'
```

The exact [`nvfp4_w4a4` key](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/__init__.py#L1345) is important. A second trial replaces only the value with `b12x`. [`FlashInferB12xNvFp4LinearKernel`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/nvfp4/flashinfer.py#L371) requires SM12x and the FlashInfer B12x implementation. [`B12xNvFp4LinearKernel`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/nvfp4/b12x.py#L53) is a distinct native path with feature detection and FlashInfer>=0.7.2 requirements. The installed0.7.4 meets the version threshold; actual feature loading and representative shape performance remain runtime gates.

The generic FlashInfer CuteDSL W4A4 and TRTLLM GEMM choices in this vLLM pin are SM100-family gated. B12x is the explicit SM12x choice; SM100/B200 performance claims cannot establish it is faster here. A later cuDNN experiment is available through [`FlashInferCudnnNvFp4LinearKernel`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/nvfp4/flashinfer.py#L313). Do not silently switch to `nvfp4_w4a16`: that changes activation precision semantics and the comparison.

SGLang's [`Fp4GemmRunnerBackend`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/fp4_utils.py#L94) has no B12x option in this pin. Auto resolves to FlashInfer CUTLASS on SM120. Its [`CompressedTensorsW4A4Fp4.apply_weights`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/compressed_tensors/schemes/compressed_tensors_w4a4_nvfp4.py#L138) uses the common [`fp4_gemm`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/modelopt_quant.py#L133), which forwards the selected backend to FlashInfer `mm_fp4`. Therefore `--fp4-gemm-backend flashinfer_cudnn` is a concrete W4A4 candidate if profiling warrants it. Installed CUDA13/cuDNN9.20 exceeds the CLI's documented dependency minimum; that is not proof of this shape/hardware combination. Keep a bounded smoke test before benchmarking. Adding B12x to this SGLang revision would be implementation work, not a supported flag.

## Draft width, cache window and measurement

Compare effective verify widths: vLLM's `num_speculative_tokens=7` creates `num_query_per_req=8`; SGLang's DFlash block/`speculative_num_draft_tokens=8` names the verify width. Do not compare the two raw flag values as though one drafts more. Try matching effective widths4,8,16 only if the pinned draft implementation accepts them; retain exact checkpoint training/default-width evidence and quality checks. Width16 is a hypothesis, not an approved model-quality claim.

Record proposed, verified, accepted and step counts with their actual definitions. Optimize accepted/output tokens per wall second, not acceptance percentage alone. Structured output, tool transitions, short answers and reasoning can have different acceptance and overhead. The current stacks also differ in draft KV precision/window: vLLM004 uses BF16 draft KV with its native mixed full/sliding layout, while the SGLang candidate uses FP8 draft KV and a configured16K draft window. Report this distinction with results; a shorter draft window does not reduce the target's128K capability, but may change acceptance and must be validated at long contexts. Do not present it as an isolated engine-only comparison.

For each candidate: warm the relevant shapes/autotune, run identical fixed workloads at concurrency1 and2, report output t/s per request and aggregate, then test both independent near128K contexts. Keep short/general, reasoning, code, tools and long contexts separate. Preserve no-speculation controls. Run a short profiler capture separately from timing runs; establish GEMM versus attention versus draft/selector versus CPU-gap shares. A peak-memory failure, logical retraction at required capacity, or failed structured/tool behavior disqualifies a candidate regardless of speed. Lower memory alone earns no preference.

Pinned original files downloaded for this audit are enumerated with SHA256 and immutable links in `throughput-source-manifest.json`. Related audit: `SGLANG-PAIR-CAPACITY.md`. No engine, launcher, package or remote process was changed by this research task.
