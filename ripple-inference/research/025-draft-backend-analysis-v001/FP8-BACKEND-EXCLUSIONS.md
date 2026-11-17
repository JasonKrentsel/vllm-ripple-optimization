# Exact-pin FP8 backend eligibility

Keep the current CUTLASS FP8 path. This source audit finds no high-priority drop-in replacement that preserves our dynamic per-token activation scales and static per-channel weight scales. It does not claim CUTLASS is universally fastest, and no additional backend was run on a GPU for this audit.

The target is `RedHatAI/Ripple-65B-Preview-NVFP4` at `b23d6f294102d2266a77f166bd0a35574579810b`. Its compressed-tensors `quantization_config.config_groups.group_0` explicitly declares symmetric8-bit float, dynamic `token` activation scaling and static `channel` weight scaling. The MLP's separate NVFP4 group remains fixed. Current draft `quantization:"fp8_per_channel"` uses online per-channel FP8 weights with per-token FP8 activations; its original BF16 checkpoint remains immutable. These FP8 GEMM semantics are independent of the target/draft KV cache dtype. See the [pinned target config](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json).

All vLLM links below refer to installed commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`, inspected from the local exact source checkout. `SOURCE-FP8.json` records inspected local-byte hashes, target config hash and selected metadata.

| Candidate |Exact source restriction|Disposition|
|---|---|---|
| Current `CutlassFP8ScaledMMLinearKernel` |Accepts the existing format; explicitly handles dynamic token scales and passes scales into fused CUTLASS GEMM.|Retain measured reference.|
| `FlashInferFP8ScaledMMLinearKernel` |Both activation and weight scales must be per-tensor.|Ineligible for our per-token/per-channel tuple.|
| `B12xTensorFP8ScaledMMLinearKernel` |SM12x support alone is insufficient: both activation and weight scales must be static per-tensor.|Ineligible without changing activation/weight scaling semantics.|
| Fused `RowWiseTorchFP8ScaledMMLinearKernel` |`is_supported` requires ROCm.|Ineligible on CUDA SM120.|
| `ChannelWiseTorchFP8ScaledMMLinearKernel` |Accepts non-per-tensor scales, uses FP32 intermediate `torch._scaled_mm`, then separate row/channel scale multiplication and bias.|Source-compatible fallback; not recommended as a priority speed trial without evidence.|
| Marlin FP8 |Weight-only FP8 path, `executed_activation_key` returnsNone.|Not the same FP8-activation computation.|
| Humming FP8 |Requires Humming and `executed_activation_key` returnsNone; converts into its own layer representation.|Not a proven semantics-preserving drop-in for the existing FP8 activation path; no installation proposed.|
| FP8 block/MXFP8/DeepGEMM paths |Different quantization keys/scale granularity; selected through separate block/MX registries.|Not substitutes for this checkpoint's existing per-channel format.|

Relevant primary source:

- [CUTLASS FP8 input scales and application](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/cutlass.py#L153): token-scale handling around173 and fused invocation around255.
- [FlashInfer FP8 eligibility](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/flashinfer.py#L55): per-tensor restriction.
- [B12x tensor FP8 eligibility](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/b12x.py#L220): static per-tensor activation and weight guards.
- [PyTorch FP8 paths](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/pytorch.py#L128): ROCm-only fused rowwise path; CUDA-compatible channelwise fallback from199, FP32 intermediate and separate scaling from241.
- [Marlin FP8 activation semantics](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/marlin.py#L30) and [Humming FP8 activation semantics](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/humming.py#L28).
- [CUDA FP8 priority list](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/__init__.py#L480) and [separate block/ordinary dispatch](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/__init__.py#L829). The ordinary Triton override in this region is restricted to batch-invariant ROCm, not a new SM120 alternative.

If a future trace justifies a diagnostic, the per-quantization selector `{"linear_backend_per_quant":{"fp8_w8a8":"torch"}}` would select the eligible Torch path for ordinary FP8 while leaving NVFP4 selection separate. It applies to both eligible target and draft FP8 layers, so it is not a draft-only knob. The separate FP32 intermediate and rounding order can change outputs. This is a source-supported candidate only; startup eligibility, actual dispatch, numerics, memory, capture, correctness and end-to-end speed remain untested. No claim that it will exceed the current fused CUTLASS path is supported here.
