# cuDNN 022 startup diagnostics

Source-only follow-up to `CUDNN-TRIAL.md`. No workspace modification, new GPU execution, or tactic override has been performed by this agent. The primary reports the pod's import preflight passed with cuDNN backend 92400, frontend 1.32.3, FlashInfer 0.7.4, the audited `gemm_base.py` SHA, CUDA uninitialized in PyTorch, and default workspace 41943040 bytes. Preserve the primary's actual probe JSON with the run; this sentence is a communicated result rather than a substitute for that artifact.

## First distinguish the failure

| Evidence | Meaning | Next bounded action |
|---|---|---|
| `CudnnWorkspaceTooSmallInCaptureError` with required and available bytes | An already selected plan needs more scratch than this stream's shared FP4 GEMM buffer. | Record exact sizes, shape/bucket, and tactic. The current candidate fails; assess an isolated pre-capture allocation change only after measuring available headroom. |
| `CudnnPlanBuildInCaptureError` | A required cuDNN plan is missing when graph capture reaches it. | Record shape/bucket and tactic; investigate eager warmup of that exact plan before capture. Increasing scratch does not resolve a missing plan. |
| `cuDNN fp4 GEMM tactic failed; falling back to default tactic=-1` | A selected tactic failed during serving and the cuDNN runner retried its default. | Preserve cache and warning. Do not attribute timing to the failed tuned tactic. A separate fresh-cache default-tactic trial may distinguish tuning from general backend failure. |
| NVFP4 kernel selection is not `FlashInferCudnnNvFp4LinearKernel` | Requested dispatch did not take effect. | Inspect batch-invariant override or backend selection errors before claiming a cuDNN result. |
| OOM or >=70,000,000,000 bytes at any stage | Candidate violates the constraint. | Reject this candidate; retain the memory trace and stage of failure. |

Do not set `FLASHINFER_ALLOW_CUDNN_PLAN_BUILD_IN_CAPTURE=1` as a fix. At this pin it downgrades the explicit unsafe-plan-build error to a warning. It does not prewarm the plan, allocate correct scratch, or establish capture safety.

## Workspace ownership and controls

`mm_fp4` has no workspace-size argument. The audited path reads `gemm_base.DEFAULT_WORKSPACE_SIZE`, then obtains `_get_stream_cache_buf("mm_fp4_workspace", size, device)`. The constant is 40 MiB. No environment setting for this FP4 GEMM allocation is present in the inspected path.

`VLLM_FLASHINFER_WORKSPACE_BUFFER_SIZE` is **not this buffer**: its consumers are attention backends, including FlashInfer attention and MLA. Raising it would allocate additional memory without fixing the FP4 GEMM scratch requirement.

The actual cuDNN requirement is queried from the selected graph plan at execution. With backend 92400, the FP4 runner enables override-shape graphs because that API requires >=92301. The required workspace can depend on the actual override shape and selected engine/knob tactic. Preserve the concrete failing value rather than assuming one universal workspace size.

Scratch is cached by name, device, and raw CUDA stream. The same stream can reuse its buffer; different streams receive distinct buffers. The utility uses a private memory pool and retains old buffers when growing so captured pointers remain valid. Consequently, a late increase can temporarily retain both old and new allocations. A hypothetical future patch should set the required bound before any FP4 call, tuning, or graph capture in every worker, preserve per-stream behavior, and measure the whole-device peak. A module-constant override also affects other FlashInfer GEMM scratch sites using the same constant; it is not intrinsically NVFP4-only. No patch is prepared here.

The cuDNN helper itself never resizes that shared buffer. If the plan needs more, it makes a call-local allocation outside capture and emits a warning; inside capture it raises. The eager warning can therefore reveal a needed bound before capture fails. These safeguards should remain intact in any later candidate.

## Existing tactic controls

`VLLM_FLASHINFER_AUTOTUNE_SKIP_OPS=fp4_gemm` is an exact supported selective warmup control. In the active skip context, `AutoTuner.choose_one` returns the first runner and tactic -1. The forced backend keeps that runner cuDNN. Outside tuning, a cache miss likewise returns tactic -1; a cache hit can still select a stored winner. Use a **new isolated cache** for such a diagnostic and preserve the original tuned cache. Merely setting the skip variable does not prove a preexisting winner was invalidated.

`--disable-flashinfer-autotune` exists but is broader: it skips all FlashInfer autotuning. Prefer the selective control if a measured failure is specifically FP4 tactic-dependent. Neither control is proposed for the initial 022 trial, and neither is guaranteed to resolve a plan-build or workspace error.

`FLASHINFER_TACTICS_BLOCKLIST` loads an offline blocklist when constructing the AutoTuner and filters enumerated tuning candidates. This audit does not validate a blocklist file schema or propose entries. Do not treat it as evidence that a previously cached tactic has been removed. A valid targeted blocklist would need separately reviewed metadata, exact tactic identities, and a fresh tuning run.

cuDNN tactics are serialized as `(engine_id, sorted_knob_pairs)`. The implementation resolves those back to the current graph's plan; a raw plan index is not a portable tactic identity. It keeps captured cuDNN graphs alive to avoid evicting runtime-compiled kernels behind CUDA graph replay. Do not clear graph caches or replace plan objects in an active serving process.

## Pinned source locations

- vLLM commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`: `vllm/envs.py:1948` (skip-op parsing), `:1967` (attention workspace variable), `vllm/model_executor/warmup/kernel_warmup.py:390`, `:403`, `:515` (warmup), `vllm/v1/attention/backends/flashinfer.py:194`, `:1383` (attention buffer consumers).
- FlashInfer commit `77039051b0be921788dc2784ec41423b558878ec`: `flashinfer/gemm/gemm_base.py:162` (constant), `:176` (scratch safety), `:4158` (override-shape version), `:4174` (captured graph retention), `:4184` (workspace queries), `:4207` (engine/knob tactics), `:4333` (unsafe capture opt-in), `:4637` and `:4820` (execution), `:8125` (FP4 runner), `:10096` (public signature), `:10254` (scratch acquisition).
- FlashInfer `flashinfer/utils.py:279` (per-stream scratch), source SHA256 `84a5963f7a2fd0b56fe9c7653165f9764f692090253553e31f099be41f2169fb`.
- FlashInfer `flashinfer/autotuner/autotuner.py:1835` (blocklist loading), `:2570` (cache-miss fallback), `:2776` (skip behavior), `:2838` (runtime cache selection), `:3084` and `:3666` (blocklist filtering), source SHA256 `ec6cd1736424931bb9db0682f556c9188ab1547d11f89dc4e28c0aca346c73da`.
- `gemm_base.py` SHA256 remains `2a4b3bc59beff4cee8c620680929307919d63e516a62a6bc8df4555fafb76f30`.
