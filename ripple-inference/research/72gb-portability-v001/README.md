# Porting the measured memory budget to a 72 GB card

Use a **computed utilization fraction with the existing extensible KV-cache allocator** as the first portability configuration. Preserve the validated sizing budget of **66,794,182,411 bytes**; do not copy `--gpu-memory-utilization 0.655` onto a smaller GPU. This is a source-supported translation for a future trial. All GPU execution so far used the 96 GB card; neither 72 GB capacity nor its speed has been measured.

At pinned vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`, [`request_memory`](../../../vllm/v1/worker/utils.py) uses:

```text
B = ceil(T_cuda × utilization)
utilization_new = B_validated / T_cuda_new
B_validated = 66,794,182,411 bytes
```

`MemorySnapshot.total_memory` comes from `torch.accelerator.get_memory_info`, via `device_memory_info`; on this discrete CUDA GPU that is the CUDA memory denominator. It is not the NVML total or the marketed capacity. The saved [`exact-gpu-memory-capacity.json`](../../environment/exact-gpu-memory-capacity.json) records CUDA total101,975,851,008 bytes versus NVML total102,641,958,912. `ceil(101975851008 × 0.655)` exactly matches the budget above. The selected local checkpoint loader does not use the external-process weight-budget subtraction branch.

Illustrative arithmetic only—neither smaller-card denominator has been observed:

| Supplied CUDA total | Utilization reproducing the budget |
|---|---:|
| 72,000,000,000 bytes | 0.9276969779305555 |
| 77,309,411,328 bytes (72 GiB) | 0.8639851379492838 |

When actually porting, obtain the **new card's actual CUDA total in a separate, exiting subprocess using the pinned environment**, on an idle device. Never import/initialize CUDA in the long-lived NVML guard merely to calculate this value, and do not query during timed comparisons. For example:

```sh
uv run --no-project --python /workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python -- \
  python -c 'import json,torch; f,t=torch.cuda.mem_get_info(); print(json.dumps({"cuda_free_bytes":f,"cuda_total_bytes":t}))'
```

After that process exits, use its `cuda_total_bytes` as the input to the CPU-only calculator:

```sh
uv run --no-project --python /workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python -- \
  python calculate_utilization.py --cuda-total-bytes ACTUAL_INTEGER_FROM_NEW_CARD
```

The calculator imports no Torch/CUDA/NVML. It emits a full-precision argument and verifies the pinned `ceil` formula, adjusting floating-point roundoff downward if necessary. Keep `--max-model-len 131072`, `--max-num-seqs 2`, the selected target/draft/quantization/graph/prefill tuple and the whole-device guard. The final configuration is still chosen from qualified workload evidence;026 is the pool example below, not an automatic final winner. Leave byte-cache/block overrides unset. Verify startup still uses extensible KV; if this driver lacks VMM support, the source can fall back to a different sizing mode and this is no longer an equivalent launch.

**Why not a fixed KV-cache byte argument?** The actual CLI is `--kv-cache-memory-bytes`. Supplying it bypasses memory profiling for cache sizing and disables extensible KV by default; explicitly combining it with enabled extensible KV is rejected. `--num-gpu-blocks-override` also disables that allocator. A manual byte value fixes an allocation input, but does not fix total GPU usage or preserve this tested allocation path. In particular,026's pre-final suggestion of16,896,114,443 bytes and the early16.08 GiB available-cache estimate are **not** its final committed-pool measurement. Do not copy those suggestions as if they reproduced the tested pool.

The validated path sizes physical cache after warmup/graph capture using [`measure_kv_cache_bytes`](../../../vllm/v1/worker/extensible_kv_cache.py):

```text
non_KV = initial_free − post_warmup_free − already_committed_KV
headroom = post_warmup_free + already_committed_KV
margin = max(1 GiB, floor(0.75 × transient_peak))  # this CUDA pin
cache_bytes = max(0,
    min(B − non_KV, headroom − margin)
    − max(transient_peak, torch_reservation_growth))
```

The allocator then rounds to supported blocks/physical mapping granularity. On026, the post-warmup log records56,976 blocks,13.91 GiB nominal cache and365,717 equivalent tokens. The latter is the **engine pool-capacity metric**, not a guaranteed prefix-cache budget or proof of two128K requests on a72 GB card. Same-byte sizing can yield a different pool on different hardware or after different warmup allocations. Even same-card runs showed variation:016 reported56,096 blocks/360,069 equivalent tokens;023 reported55,992/359,401. Preserve exact final startup logs and run the independent two-near-limit-request capacity test, with zero observed preemptions and actual overlap, on the new card.

The requested budget is a sizing input, **not a hard total-device allocator limit**. Initial GPU allocations, CUDA/NVML accounting differences, workspaces, graph pools, allocator growth and other processes all matter. This pin even derives Torch's reservation ceiling from available physical memory, not just `B`; therefore the external guard remains necessary. It samples about every0.1s using `max(NVML.used, NVML.total − NVML.free)` and terminates the owned process when usage exceeds70,000,000,000 bytes. Qualification requires the sampled peak to be **strictly below**70,000,000,000; exact equality does not qualify even though the historical guard's stop condition is `>`. Sampling is not proof that no briefer peak occurred. New-device startup, two128K capacity, meaningful long-context decoding, structured/tool behavior and sustained peaks must pass before claiming portability. Memory is a constraint only; lower usage earns no speed credit.

Source pins and existing026 log excerpts are in `SOURCE-AND-ARITHMETIC.json`. Four CPU arithmetic cases were executed against the exact pinned `request_memory` function extracted without importing Torch, and three invalid totals were rejected. No GPU queries, configuration edits, inference or new kernels were performed for this audit. A future byte-cache configuration is possible, but should be treated as a separate allocation-mode experiment rather than a transparent portability substitution.
