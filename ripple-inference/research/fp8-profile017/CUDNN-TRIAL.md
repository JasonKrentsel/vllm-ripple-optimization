# cuDNN NVFP4-only candidate 022

Status: **source-supported, not runtime-validated**. The existing environment already includes FlashInfer 0.7.4, `nvidia-cudnn-frontend==1.32.3`, and `nvidia-cudnn-cu13==9.24.0.43`. This proposal needs no package install, model conversion, plugin, source patch, or rebuild of vLLM. Runtime plan creation and numerical behavior still require a bounded trial.

`cudnn022/candidate-vllm-cudnn-nvfp4-022.json` derives from immutable 016, not the chunk-2048 experiment. Its SHA256 is `726d04bd061989c98bf5c1c80352154bb7c3a63626f48c07738ea1581c2bd1df`. The only appended serving arguments are:

```text
--kernel-config
{"linear_backend_per_quant": {"nvfp4_w4a4": "flashinfer_cudnn"}}
```

All previous serving arguments remain identical: Red Hat mixed target weights, FP8 target KV, FP8 per-channel draft weights, BF16 draft KV, width 7, graphs `[1,2,8,16]`, max batch tokens 1024, two sequences, and 131072 total tokens per request. Four compiler/autotune cache paths are isolated for this candidate; the exact differences are in `cudnn022/launch-diff.json`. The 70,000,000,000-byte guard remains unchanged. A chunk-2048 combination would require a separate immutable configuration and matched control.

## Why this format and GPU qualify by source

At vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`, `FlashInferCudnnNvFp4LinearKernel` accepts CUDA capability 100 or newer and uses the same weight padding, 128x4 swizzled block scales, and dynamic NVFP4 activation quantizer as the CUTLASS route. Its call explicitly sets `backend="cudnn"`. The wrapper passes block size 16 and `use_nvfp4=True`, keeps the checkpoint alpha, and converts scale storage to uint8 views. It does not select MXFP4 or the TRTLLM 8x4 scale layout. The per-quantization override applies to `nvfp4_w4a4`; the target's FP8 attention projections and draft FP8 projections retain their current backend. [Pinned vLLM kernel](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/nvfp4/flashinfer.py#L313), [wrapper](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/flashinfer.py#L1307).

FlashInfer's cuDNN FP4 requirement explicitly lists SM120 and SM121. It requires frontend >=1.13 and cuDNN backend >=91002, below the pinned installed versions. The extra SM120 backend >=91400 check concerns MXFP4, whereas this candidate keeps NVFP4. Local inspected FlashInfer source is `compatibility/evidence/flashinfer074__flashinfer__gemm__gemm_base.py`, SHA256 `2a4b3bc59beff4cee8c620680929307919d63e516a62a6bc8df4555fafb76f30`, resolved upstream commit `77039051b0be921788dc2784ec41423b558878ec`. [Availability check](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/gemm/gemm_base.py#L4091), [SM/format gate](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/gemm/gemm_base.py#L8415).

## Preflight and runtime proof

Only the primary GPU owner should stage and execute this proposal. A CPU import/version audit can run outside any measured workload, using the existing venv and with CUDA hidden:

```bash
CUDA_VISIBLE_DEVICES='' uv run --no-project \
  --python /workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python \
  -- python /workspace/ripple-opt/audit_cudnn_imports.py
```

The probe verifies locked package versions, availability of the FP4 API, and that PyTorch never initialized CUDA. It records the installed source hash and backend version. It does not instantiate a cuDNN graph or validate GPU shapes. Local checks performed for this package are syntax/config checks only; no local CUDA claim is made.

After the normal owned-run launcher, memory supervisor, authentication setup, and input snapshot capture:

1. Require the startup selection log `Using FlashInferCudnnNvFp4LinearKernel for NVFP4 GEMM`. Reject a batch-invariant override, unsupported kernel error, or fallback to a different NVFP4 kernel class. Verify FP8 kernel selection remains the control's selection. Successful loading alone is insufficient.
2. Require graph capture and the standard plain, nested-schema, adversarial-schema, and tool-call probes to pass, then the same short natural-reasoning case used for 016. Keep raw output, acceptance metrics, graphs, and whole-device memory samples. Reject any peak >=70,000,000,000 bytes or graph/correctness failure.
3. Preserve the isolated FlashInfer autotune cache and startup log. The cuDNN runner's tactics are engine/knob choices; their identity must not be inferred from a generic CUTLASS or cuBLAS kernel symbol. Search warnings for `cuDNN fp4 GEMM tactic failed; falling back to default tactic=-1`. If this appears, report that fallback and do not claim the cached tuned tactic ran. It remains a cuDNN backend fallback, not proof of a CUTLASS backend substitution.
4. If features pass and clean unprofiled output TPS is promising, use a short separate node trace to confirm actual changed NVFP4 graph nodes/timing and preserve tactic provenance. A backend selection log plus the forced call chain establishes dispatch intent; a trace is needed for the performance claim. Then run C2 and near-128K capacity/warm/cold validation before promotion.

## Risks and stop conditions

The nominal shared FlashInfer GEMM workspace is 40 MiB. A cuDNN plan may require more. The pinned implementation allocates a call-local workspace eagerly with a warning, but raises `CudnnWorkspaceTooSmallInCaptureError` during CUDA graph capture; it never resizes shared storage backing an existing graph. Treat that as a failed configuration rather than disabling graphs or editing the library to force it through. Plan/autotune transient allocations also count toward the total memory ceiling. [Workspace safety](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/gemm/gemm_base.py#L162).

The FP4 runner disqualifies failed tactics while autotuning but permits warned default-tactic fallback while serving; capture-safety errors are always re-raised. Record those cases explicitly. Backend changes can alter rounding and thus target outputs or draft acceptance despite retaining the same NVFP4 storage format. Neither bitwise equivalence nor a speed gain is claimed. Quality probes, correct reasoning, and matched output-speed measurements remain required. [Tactic failure behavior](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/gemm/gemm_base.py#L8310).

The prioritization comes from profile 017: target NVFP4 MLP GEMMs occupy about 50.324% of complete short decode cycles. A roughly 6.14% speedup in that scope would yield a 3% cycle speedup only if acceptance and all other work stayed fixed. This motivates a bounded experiment; it is not a prediction.
