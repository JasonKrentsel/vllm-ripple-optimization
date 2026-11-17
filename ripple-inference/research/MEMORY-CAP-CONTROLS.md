# Preventing allocator growth beyond the Ripple memory budget

Source audit, 2026-11-16. Engine: vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`. Installed Torch: `2.14.0+cu132`, git **`08187d9e0fba026dc8217405802ab5381dc88d90`**, allocator **native**. The primary agent inspected these values; both allocator configuration environment variables were unset. No GPU, engine or deployment changes were made for this audit.

**Prefer the native Torch environment guard for the next bounded experiment.** There is a supported control that rejects a Torch backing allocation before making it. It survives vLLM resetting its own fraction, but **does not cap total device memory**. Subtract VMM KV, other CUDA/device allocations and a reserve from the 69,000,000,000-byte operating target. Continue the 70,000,000,000-byte whole-device guard.

## Exact behavior of the supported controls

| Control | What it does in this build | Limitation |
|---|---|---|
| `--gpu-memory-utilization` | Sizes the KV budget using measured post-warmup memory. | vLLM later permits Torch growth into physical device headroom. It is not a process or whole-GPU ceiling. |
| `--kv-cache-memory-bytes`, `--num-gpu-blocks-override` | Explicit KV size/block controls. | They make extensible KV unsupported and use another allocation path; neither caps other memory. See [resolver](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/vllm.py#L3335). |
| `torch.cuda.set_per_process_memory_fraction(f)` | Limits the native caching allocator's total backing memory; normal cap failures can trigger its cached-block release/retry chain. | vLLM's [setter](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L377) calls it after warmup, overwriting an earlier API/initial fraction. |
| `PYTORCH_ALLOC_CONF=backend:native,per_process_memory_fraction:f,throw_on_cudamalloc_oom:True` | Adds an independent native-allocator policy check using the configured environment fraction. | Torch allocations only; it may reject before releasing reusable cached backing blocks, causing an earlier OOM than the ordinary retrying cap. Exact dtype/model runtime remains to be validated. |

The environment pair is documented in [PyTorch 2.14 CUDA memory management](https://docs.pytorch.org/docs/2.14/notes/cuda.html#optimizing-memory-usage-with-pytorch-alloc-conf). `PYTORCH_CUDA_ALLOC_CONF` is its compatibility alias; use one variable and record the complete string. Preserve any other deliberately configured allocator options. This experiment currently has neither variable set.

The decisive installed-source distinction is:

- [`DeviceCachingAllocator::setMemoryFraction`, line2551](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/c10/cuda/CUDACachingAllocator.cpp#L2551) changes `allowed_memory_maximum`.
- [`alloc_block`, lines3861–3895](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/c10/cuda/CUDACachingAllocator.cpp#L3861) first checks that limit, then independently checks `CUDAAllocatorConfig::per_process_memory_fraction()` when `throw_on_cudamalloc_oom()` is true. Both checks precede the driver allocation. Raising the first limit does not raise the second.
- The policy compares **`total_allocated_memory + requested backing block size`**, not `cudaMemGetInfo` usage, and not only live tensors. [Backing allocation and reserved-byte accounting, line3963](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/c10/cuda/CUDACachingAllocator.cpp#L3963) include cached/free backing and CUDA graph private pools. Allocations directly made outside this allocator are absent.
- On policy rejection, [`malloc`, line1769](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/c10/cuda/CUDACachingAllocator.cpp#L1769) bypasses the ordinary release/retry chain. The wrapper raises `OutOfMemoryError` ([line4606](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/c10/cuda/CUDACachingAllocator.cpp#L4606)). This does **not** establish that vLLM will gracefully reject just one request; an unhandled exception may terminate the worker. A budget-protecting failure still fails our serving requirement.
- The policy is native-specific ([parser](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/c10/cuda/CUDAAllocatorConfig.cpp#L92)). Do not switch to `cudaMallocAsync` or another custom allocator and assume the same guarantee. vLLM's [temporary max-split settings](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu_worker.py#L445) preserve the existing settings string in this pinned version.

## Calculate the guard in bytes

Let `D` be CUDA device-properties `total_memory`, the denominator used by Torch's policy. Let `K` be **actual physically committed VMM bytes**, including segment granule rounding. Let `R` be Torch reserved bytes. Sample both NVML whole-GPU used bytes and `D - cudaMemGetInfo.free` on the same idle worker; use the larger value as `U` and record their difference. Define `N = U - R - K`, the measured device usage outside Torch and VMM KV. Reject inconsistent negative accounting rather than inventing headroom.

```text
C = 69,000,000,000                    operating target, literal bytes
X = explicit reserve for later outside-allocator growth
A = floor_to_MiB(C - K - N - X - 1)  maximum Torch backing bytes
f = round_down(A / D)                 environment fraction

Reject if A <= 0 or existing Torch reserved bytes exceed A.
```

The local helper `memory-cap-candidate/make_allocator_guard.py` requires these measurements as explicit inputs, defaults `X` to 1,000,000,000 bytes, and prints a proposed configuration only. It does not configure a process. Example invocation shape:

```text
python make_allocator_guard.py --device-total-bytes D --kv-physical-bytes K \
  --outside-torch-and-kv-bytes N --torch-reserved-bytes R
```

Replace the letters with measured integers; do not execute this placeholder literally. The optional snapshot extension below reports these quantities. A source estimate may be used to select an initial conservative experiment but must remain labeled an estimate; arbitrary `f=0.55` is not a proven total-device bound.

For candidate004 the primary agent reports 40,872 final blocks. Their **logical** size is `40872 × 262144 = 10,714,349,568 bytes`. Use `kv.physical_bytes`, not this multiplication, when setting the guard: [physical accounting](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L300) rounds each segment. A changed backend, KV group layout, chunk size, capture policy or final block count requires recalculation.

The VMM pool is genuinely outside Torch: [`ExtensibleTensor._map_chunk_at`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/extensible_tensor.py#L114) allocates via the driver and maps it at a stable address. It may empty Torch's unused cache after a driver allocation failure, but Torch's fraction does not constrain that VMM allocation. Setting a lower Torch fraction does not remap or invalidate existing KV graph addresses.

## What remains outside enforcement

The cap bounds the audited native Torch allocator. It does not intercept VMM commit/recommit, CUDA context and module/JIT loading, library-owned workspace, NCCL, a custom allocator, or another process. Resident versions of these are included in measured `N`/`K`; later growth is only covered by `X` and the extra 1GB between operating target and hard rejection ceiling. Their maximum is unknown without workload evidence. The source's own CUDA non-Torch reserve is **512 MiB** ([constants](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L50)); that is an implementation heuristic, not an SM120 guarantee.

The bound is conditional: if KV remains fixed and outside-allocator growth stays within `X`, then `Torch backing <= A` keeps total use below `C`. Neither the environment guard nor a post-allocation sampler proves an unconditional physical-device ceiling. In particular, extensible-KV warmup can temporarily commit blocks based on physical free memory before final sizing ([warmup commitment](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L281)); subtract a startup upper bound if startup must be constrained proactively too. Recheck startup peaks on every candidate.

## Optional extension and control client

Files in `memory-cap-candidate/` are **inactive, source-reviewed research candidates, not GPU-validated deployment code**. Prefer the environment pair first. The extension is useful when an active-worker snapshot or an exact byte cap after final KV commitment is needed.

- `ripple_memory_cap.py`: exact engine/Torch pin checks; TP1/PP1/DP1 and native allocator checks; NVML/CUDA/Torch/VMM accounting; fail-before-cap if the budget cannot fit existing reservation; idempotent, non-increasing cap through vLLM's own setter. It changes no VMM mapping or block count.
- `ripple_cap_middleware.py`: dedicated `/ripple-memory-cap` control route with a separate bearer secret, loopback client restriction, fixed `apply`/`status` operations, and a gate keeping inference closed until the cap validates. Application waits for all this frontend's streaming requests to finish. Use exactly one API frontend. The middleware disables unneeded developer/weight-update routes.
- `control_client.py`: loopback-only origin, no HTTP proxy or redirects, token read from environment, no arbitrary RPC method or adjustable ceiling supplied by the client.
- `make_allocator_guard.py`: preferred env-only configuration calculator.
- `test_candidate.py`: seven CPU tests passed for arithmetic, inability-to-fit handling, non-increasing reapplication, fraction rounding, authentication, method allowlisting and the inference gate. These use immediate in-memory ASGI calls; no network, Torch, CUDA, live worker or concurrency stress was tested.

The supported extension hook is called after device/distributed initialization and before model loading ([worker_base.py:384](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/worker_base.py#L384)). Existing worker-method name conflicts are rejected ([line331](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/worker_base.py#L331)), so this extension adds a new RPC method rather than overriding lifecycle methods. The middleware calls [`AsyncLLM.collective_rpc(method, timeout, args, kwargs)`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/engine/async_llm.py#L1277) internally. Custom ASGI middleware is loaded by the [documented CLI implementation](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/middleware/register.py#L65).

Do **not** turn on `VLLM_SERVER_DEV_MODE` merely to expose `/collective_rpc`. That route exists only in developer mode, and [normal API-key authentication](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/middleware/authenticate.py#L12) guards only `/v1`, `/v2`, `/inference` and `/cohere` prefixes. Our optional route avoids enabling the unrestricted developer RPC surface.

The extension's post-warmup API cap is a serving-phase control. It does not constrain earlier initialization, and later weight-update code can [temporarily lift the stored cap](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L742). The candidate therefore disables those external lifecycle routes and requires restarting/revalidating before changing weights, sleep state or KV layout. The environment policy is more durable because vLLM's setter does not change that independent policy.

## If an engine patch becomes necessary

Keep the patch opt-in and pin it as a separate candidate. At the existing [`measure_kv_cache_blocks` cap calculation](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L682), clamp the Torch budget using **prospective** `kv_cache.physical_bytes_for(num_blocks)`, whole-device observed use and explicit reserve before final KV commitment. Fail when existing resident memory cannot fit; do not silently raise the cap or shrink/overwrite live KV. Keep using `set_torch_memory_limit` so stored state matches Torch's actual limit.

For startup coverage, a prospective check must also cover every VMM commitment (including warmup, recommit and weight updates), and the Torch limit must be reduced before growing KV. Any check must use the rounded physical increment and preserve existing virtual addresses; do not replace `ExtensibleTensor` with a Torch allocation. A Python check still cannot atomically constrain unrelated direct CUDA allocations or other processes. This is a larger change than the env guard, and is not justified until the simpler candidate is measured.

## Validation before adoption

1. Preserve the failed003 evidence. Its observed 70,200,852,480-byte peak rejects that candidate regardless of earlier long-context passes.
2. Launch an isolated candidate with the exact environment pair and unchanged allocator backend. Capture the effective allocator settings string; `get_per_process_memory_fraction()` alone reports the API-set limit and can misleadingly show vLLM's larger value even while the independent environment policy is active.
3. Verify final KV blocks and simultaneous capacity remain sufficient. Any startup/serving OOM fails reliability; do not call it a successful memory-cap configuration.
4. Repeat distinct two-context capacity, agentic/code/schema/tool workloads, varied output lengths and mixed prefill/decode. Record whole-device memory, Torch reserved/allocated, VMM physical bytes and `num_oom_rejections` when exposed. Preserve the raw violation/error path.
5. Keep the supervisor guard. Source-level cap support is not proof that this exact deployment stays below budget or avoids OOM.

Source snapshots: `work/reference-build/installed-vllm/` and `work/reference-build/torch-memory-cap/installed/`. The earlier `torch-memory-cap/` root holds a separately labeled release-tag cross-check; use the **installed** subdirectory for conclusions about this wheel. `memory-cap-candidate/source-manifest.json` records precise revisions and hashes.
