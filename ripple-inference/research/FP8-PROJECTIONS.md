# Exact Red Hat FP8 projection backend audit

Keep the baseline CUTLASS FP8 projections for the next native NVFP4 B12x trial. The obvious B12x/FlashInfer FP8 alternatives do not accept this checkpoint's scale layout in pinned vLLM. The exact per-quantization selector is **`fp8_w8a8`**. This is separate from `nvfp4_w4a4` and from FP8 KV attention.

The pinned Red Hat config (SHA256 `29337ac605c3e2f9a7d7756dd43a874480bc173849e07b6da162cabe6e0a6bed`) specifies FP8 **dynamic per-token activations and static per-channel weights** for self-attention projections. It is not static tensor FP8 or128x128 block FP8. The compressed-tensors loader maps these to `kFp8DynamicTokenSym` and `kFp8StaticChannelSym`, creates E4M3FN weights, retains channel scales, and transposes the matrix for the scaled-MM interface. Actual local tensor header inspection is included as an optional CPU check in `audit_native_b12x_imports.py`; this subagent has not read remote weight headers. [Pinned checkpoint](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json), [loader mapping](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/quantization/compressed_tensors/schemes/compressed_tensors_w8a8_fp8.py#L54).

| Backend override for `fp8_w8a8` | Exact-pin verdict |
|---|---|
| `cutlass` | Compatible; baseline005 actually logs `CutlassFP8ScaledMMLinearKernel`. Fused scaling accepts the checkpoint's token/channel scales. |
| `b12x` | Its regular FP8 class requires static per-tensor activation **and** weight scales. It rejects this format; installing another package does not fix that. Its block class requires a different block-quantized checkpoint. |
| `flashinfer_cutlass` | Its regular FP8 class requires per-tensor A/W scales. It rejects token/channel scales. |
| `flashinfer_trtllm`, `flashinfer_b12x`, `flashinfer_cutedsl` | No regular FP8 class in these backend mappings. The selector can warn and fall back to auto, so a successful launch is not proof that a new FP8 implementation ran. |
| `torch` | Source-compatible `ChannelWiseTorchFP8ScaledMMLinearKernel`; preserves requested activation quantization. It uses a FP32-output GEMM plus separate scale/bias conversion and can lose quantization fusion. A bounded comparison is possible, but it is a low-priority fallback, not a source-supported speed improvement. |
| `marlin`, `humming` | Existing wrappers accept the weights but report an unquantized executed activation key, making them W8A16-style fallbacks rather than the requested W8A8 operation. vLLM warns, or rejects with `VLLM_STRICT_QUANT_SCHEME=1`. Excluded from the current keep-FP8-format-fixed trial. Humming0.1.19 is already installed. |

Sources: [FP8 selector and backend map](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/__init__.py#L800), [native B12x predicate](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/b12x.py#L221), [FlashInfer predicate](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/flashinfer.py#L59), [Torch channel path](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/pytorch.py#L199), [activation-fallback policy](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/quantization/utils/quant_utils.py#L364).

The pure `can_implement` predicates were evaluated locally against the checkpoint metadata without Torch/vLLM imports or GPU calls. B12x=false, FlashInfer=false, CUTLASS=true, Torch-channel=true; source hashes and reasons are in `fp8-source-format-report.json`. This only proves the format predicates, not device/JIT availability.

The baseline is already an SM120-specific CUTLASS implementation with small-M16/M32/M64 dispatch and a default larger tile. Those choices are compiled into the source, with no runtime tile override in this dispatch. Changing them would require a separate kernel build and evidence, rather than a configuration-only experiment. [Exact SM120 dispatch](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/csrc/quantization/w8a8/cutlass/c3x/scaled_mm_sm120_fp8_dispatch.cuh#L155).

Prioritize native NVFP4 B12x, which preserves the target's quantization scheme, ahead of the low-priority Torch FP8 fallback. If the latter is eventually warranted, isolate only:

```text
--kernel-config '{"linear_backend_per_quant":{"fp8_w8a8":"torch"}}'
```

Or retain a previously validated explicit NVFP4 override in the same dictionary. Require `Selected ChannelWiseTorchFP8ScaledMMLinearKernel for CompressedTensorsW8A8Fp8`, unchanged NVFP4 dispatch, feature/quality smokes, unprofiled matched output TPS, and the whole-device70e9-byte ceiling. The extra FP32 intermediate/work and altered fusion may make it slower. Do not reinterpret startup or format eligibility as a speed win.

Native B12x accessors are supplied by the pinned FlashInfer distribution; the native NVFP4 import-only probe checks `get_b12x_blockscaled()`/`get_b12x_intrinsics()` and required exports without calling device support or compiling. No new dependency installation is proposed. The primary agent subsequently reports its own idle-device eligibility check passed and native NVFP4 trial011 launched; that result is separate from this source audit.
