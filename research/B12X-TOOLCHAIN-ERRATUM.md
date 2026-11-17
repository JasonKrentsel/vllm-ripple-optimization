# B12x toolchain eligibility: PATH-only check was too strict

The primary agent reports that the isolated installed-environment audit passed package pins, CuTe imports, the B12x export, exact vLLM configuration parsing, `has_flashinfer_b12x_gemm()`, and the no-CUDA-initialization check. Only the helper's `ninja_and_nvcc_discoverable` assertion failed: Ninja was found, while `shutil.which("nvcc")` and `shutil.which("ptxas")` returned null. **This does not disqualify the candidate. Proceed with one bounded runtime probe under the existing memory supervisor after the current experiment.** This is source eligibility, not a claim that B12x compiled or passed a request.

The original audit/report is preserved. Its PATH-only assertion is an overstrict diagnostic, not a required B12x capability gate. No package upgrade or toolkit installation is justified by that result alone.

## Exact source path

* Pinned vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72` resolves NVCC through `CUDA_HOME`/`CUDA_PATH`, then PATH, then `/usr/local/cuda/bin/nvcc`. Its general FlashInfer availability guard accepts either an available cubin package or NVCC resolved through that search plus Ninja on PATH. `has_flashinfer_b12x_gemm()` additionally requires the CuTe package and B12x GEMM export. Thus the passing predicate already passed vLLM's own broader guard; a null PATH lookup does not contradict it. It does not identify which fallback passed. [vLLM discovery and guards](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/flashinfer.py#L69).
* FlashInfer `v0.7.4` routes its B12x runner through `_compile_block_scaled_gemm`, whose compile closure calls `cute.compile(..., options="--opt-level 2 --enable-tvm-ffi")`. This is CuTe DSL compilation, rather than NVCC compilation of a C++ GEMM template. [B12x runner](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.4/flashinfer/gemm/gemm_base.py#L9654), [CuTe compile closure](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.4/flashinfer/gemm/gemm_mm_fp4_cute_dsl.py#L183).
* NVIDIA's versioned CuTe DSL 4.8 FAQ explicitly says NVCC/NVRTC are not required and identifies the wheel as the compiler distribution. It also describes PTX-to-SASS compilation using the CUDA PTX compiler. This does **not** establish that a separately discoverable `ptxas` executable must be on PATH. The inspected Python path delegates to the packaged MLIR compiler pipeline; actual native-library/assembler availability remains a JIT runtime check. We do not infer success merely from imports. [Official 4.8 FAQ](https://docs.nvidia.com/cutlass/4.8.0/media/docs/pythonDSL/faqs.html), [packaged compiler frontend source](https://github.com/NVIDIA/cutlass/blob/v4.8.0/python/CuTeDSL/cutlass/base_dsl/compiler.py#L221).
* FlashInfer's B12x CUDA-version check first tries toolkit NVCC via the broader toolkit search, but catches missing/broken NVCC and falls back to `torch.version.cuda`. Therefore even that version check does not require PATH NVCC. The installed PyTorch is `2.14.0+cu132`. [Exact version fallback](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.4/flashinfer/jit/cpp_ext.py#L68).

## Selection and compatibility boundaries

Use the staged candidate's only override:

```text
--kernel-config '{"linear_backend_per_quant":{"nvfp4_w4a4":"flashinfer_b12x"}}'
```

Keep the Red Hat FP8 attention projections on their baseline backend. Do not replace this with global `linear_backend`, the native `b12x` backend, or a misspelled `nvfp4` quantization key. Preserve the baseline DFlash width for the first B12x comparison so the GEMM change is isolated.

The exact FlashInfer B12x requirement accepts SM120/121, requires CUDA >=12.9 for NVFP4 (>=13.0 is the separate MXFP4 case), K divisible by32, and the 128x4 scale layout. It rejects 8x4 scales. The pinned vLLM B12x path selects 128x4; its special 8x4 path is restricted to TRTLLM. The installed CUDA13.2 stack and SM120 match these source prerequisites. Shape-specific kernel tactic eligibility and JIT compilation remain runtime checks. [Requirements](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.4/flashinfer/gemm/gemm_base.py#L8614), [vLLM B12x class](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/nvfp4/flashinfer.py#L371), [layout selection](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/flashinfer.py#L1307).

`VLLM_BATCH_INVARIANT=1` can override the NVFP4 selector; a disabled-kernel list can also exclude the intended class. Require the startup dispatch log `Using FlashInferB12xNvFp4LinearKernel for NVFP4 GEMM`, and confirm executed B12x kernels in a bounded diagnostic profile if startup and smoke tests pass. There is no new numerical tolerance flag required for this selection, and this audit proposes no relaxation of task correctness or schema/tool tests. Different GEMM arithmetic may produce different floating-point outputs; bitwise identity to CUTLASS is not promised.

## Bounded next experiment

1. Freeze a separate B12x configuration/input snapshot; retain the original CPU report with this erratum. Start under the unchanged literal70,000,000,000-byte whole-device guard. First-use compilation/repacking/workspace peaks count.
2. Require actual B12x dispatch and the existing ordinary streaming, nested JSON-schema, adversarial schema, and executed tool-call smokes. Stop on startup/JIT errors or required-feature regressions; record the precise exception before considering any toolchain changes.
3. Run the same correct natural reasoning fixtures and cumulative-token phase accounting as baseline005. Compare unprofiled output TPS with matched cache conditions; profile separately to establish the intended kernel was exercised. A speed improvement on one task is not a general winner.
4. Only retain a promising candidate after the concurrent near-limit capacity and feature/quality gates. The primary agent reports NVFP4 MLP GEMMs account for48.3% of its current profile's GPU kernel time, making this a justified next speed experiment; that figure is parent-provided runtime evidence, not measured by this source audit.

No remote changes, GPU initialization, compilation or benchmark was performed by the compatibility subagent. Source hashes are recorded in `B12X-TOOLCHAIN-ERRATUM.sources.json`.
