# Portable memory budget for Ripple on a future 72 GB GPU

Audit: 2026-11-17 UTC. Exact vLLM revision: `2deea9af98f5d26334fa98cde44df2db4a09ba72`. Reference runtime: `baseline-vllm-dflash-fp8kv-004`. This is a source audit and deployment proposal; **no 72 GB GPU has been tested**.

**Preserve the tested VMM allocation path first: translate its absolute requested-memory budget to the destination GPU's actual CUDA capacity. Do not copy `--gpu-memory-utilization 0.655` to a smaller GPU.** In this vLLM pin, `--kv-cache-memory-bytes` disables extensible/VMM KV allocation, so it is a useful separate trial, not a behavior-preserving replacement. Keep the 70,000,000,000-byte whole-device guard in either case. Neither flag enforces that whole-device ceiling by itself.

The objective remains output tokens/second. A portable budget must retain two independent 131,072-token contexts, speculation, graph coverage and required features. Lower memory use is not a performance improvement.

## What was actually measured

| Item | Evidence/value | Interpretation |
|---|---|---|
| Device | RTX PRO 6000 Blackwell Server Edition, SM120 | Not the eventual RTX 5000 |
| NVML total | **102,641,958,912 bytes** | Raw between-server measurement; agrees with the older 97,887 MiB display |
| CUDA memory-info total | **101,975,851,008 bytes** | Raw between-server measurement; device-properties total agrees. This is the utilization denominator |
| vLLM requested budget | **66,794,182,411 bytes** = `ceil(101975851008 × 0.655)` | Exact budget reconstructed from measured CUDA total; old startup log rounds to 62.21 GiB |
| Model load | **49.14 GiB**, rounded | Target plus draft model-runner loading footprint, before full serving allocations |
| Final KV pool | **40,872 blocks × 262,144 = 10,714,349,568 logical bytes** | Final post-warmup pool, not the earlier 11.74 GiB provisional budget |
| Capacity log | **262,349 tokens; 2.00× at 131,072** | Group-aware capacity, with small spare-block margin |
| Sampled whole-device peak | **68,416,176,128 bytes** | 1,583,823,872 bytes below the user's ceiling in this run |
| Capacity runtime gate | Two 128,992-token prompts, each generating 2,048 tokens; overlapping decode, running=2, no observed preemptions | Memory/concurrency pass. That fixture's retrieval-answer check was false; this is not a quality pass |

Local evidence: `outputs/ripple-inference/hardware.json`; `environment/provenance.json`; and `results/baseline-vllm-dflash-fp8kv-004/{config.json,state.json,server.log,gpu-telemetry.jsonl,capacity-cold-001/summary.json,capacity-cold-001/capacity-evidence.json}`. Log lines 57, 60, 108–112 give model load, LBNHC layout, memory sizing and final capacity. Telemetry records used bytes but not exact total bytes.

The primary subsequently measured exact capacity between servers; the unchanged raw record is [exact-gpu-memory-capacity.json](exact-gpu-memory-capacity.json), copied from `work/exact-gpu-memory-capacity.json`. CUDA total and NVML total differ by 666,107,904 bytes. The reconstructed budget assumes the device/driver capacity was unchanged since 004, consistent with its rounded startup log. The VMM granularity and segment list remain unrecorded. Do not multiply the advertised “96 GB” by 0.655.

## Exact meaning of the two allocation controls

### Keep extensible/VMM allocation: derive the fraction from bytes

[`request_memory`, worker/utils.py:795–860](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/utils.py#L795) computes:

```text
B = ceil(D × gpu_memory_utilization)
```

`D` is `MemorySnapshot.total_memory`. [`MemorySnapshot.measure` and `device_memory_info`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/mem_utils.py#L105) obtain it from `torch.accelerator.get_memory_info(device)[1]` (CUDA memory-info total). It is not the advertised capacity, NVML total, free memory, or necessarily the device-properties total used by another allocator policy.

Freeze `B_source = 66,794,182,411` bytes. For a destination with measured `D_destination`, generate `f_destination = B_source / D_destination`. The CPU-only [portable_budget.py](portable_budget.py) calculator adjusts at most a few floating-point ULPs so the pinned formula `ceil(D_destination × f_destination)` reproduces that exact integer; it rejects insufficient total capacity and prints a round-trip CLI value. It neither imports CUDA nor launches an engine.

```text
python portable_budget.py --cuda-total-bytes ACTUAL_CUDA_TOTAL_BYTES
```

Use the returned `gpu_memory_utilization_cli` string in a new candidate config. Do not round it to three decimals. The calculator's default retains 004's allocation budget; `--budget-bytes` creates a different candidate. There are **3,205,817,589 bytes** between this requested budget and the whole-device ceiling, but they are not wholly unused: 004's observed peak exceeded the budget by **1,621,993,717 bytes**. Initial CUDA/runtime allocations and later Torch/non-Torch growth are outside a simple budget-to-peak equivalence.

| Hypothetical CUDA-reported total, not a card specification | Old fraction 0.655 requests | Fraction reproducing 66,794,182,411 bytes |
|---|---:|---:|
| 72,000,000,000 bytes | 47,160,000,000 bytes | `0.9276969779305555` |
| 72 GiB = 77,309,411,328 bytes | 50,637,664,420 bytes | `0.8639851379492838` |

Both old-fraction budgets are below the approximately 52.76-billion-byte model-loading footprint. The higher destination fraction simply preserves the original absolute budget; it is not permission to exceed 70 GB. These rows are arithmetic illustrations, **not measured capacities of an RTX 5000**.

VMM post-warmup sizing is [`measure_kv_cache_bytes`, extensible_kv_cache.py:592–618](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L592):

```text
non_kv_used = initial_free - current_free - committed_KV
transient = max(profiled/warmup allocated peak, Torch reservation growth)
margin = max(1 GiB, 0.75 × profiled/warmup allocated peak)   # CUDA
KV_budget = max(min(B - non_kv_used,
                    current_free + committed_KV - margin) - transient, 0)
```

This preserves measured graph/activation accounting and remains bounded by destination physical headroom. It does **not** promise the same final block count: driver allocations, backend choices, workspace sizes, graph pools and warmup can differ. Require the destination's final capacity to pass before admission. vLLM may warn about a fraction above 0.7 withholding memory; the user's absolute ceiling remains authoritative.

### Explicit KV bytes: one combined pool, a different startup path

The exact CLI is **`--kv-cache-memory-bytes 10714349568`**. Use the full integer to avoid decimal/binary suffix ambiguity. This is a proposed reproduction of 004's logical pool, not a tested command.

- [`CacheConfig.kv_cache_memory_bytes`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/cache.py#L388) specifies per-GPU KV budget. It is not target-only memory, a total server cap, or a separate allowance for every attention group.
- [`VllmConfig._resolve_extensible_kv_cache`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/vllm.py#L3334) disables VMM when bytes are specified; explicitly requesting both is an error. `num_gpu_blocks_override` also disables VMM, so it is not a shortcut to freeze the current VMM pool.
- [`GPUWorker.determine_available_memory`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu_worker.py#L716) still runs `profile_run` to compile the maximum token shape, but skips the automatic memory-size measurement and returns the explicit byte budget, after multimodal-IPC reservation if relevant. Ripple here is text-only. The utilization setting no longer sizes KV; startup free-memory checks can still consult the resolved utilization through `request_memory`.
- Target and draft attention layers enter the same worker KV configuration: [`GPUModelRunner.get_kv_cache_layer_configs/initialize_kv_cache`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/model_runner.py#L656) retains draft layer identities and constructs both backend groups from that configuration.
- [`get_kv_cache_configs`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_planning.py#L1435) converts one per-worker byte budget into `floor(bytes / pool_bytes_per_block)`; [`get_kv_cache_config_from_groups`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_planning.py#L583) uses padded group/layout geometry and aliases group views into one backing allocation. The draft's BF16 cache is included, not added as an independent second full budget.

With identical 004 geometry, 10,714,349,568 bytes gives 40,872 blocks. It does not give that count if page sizes, packing, backends, draft dtype or the config builder change. Static allocation occurs before the final graph/warmup process, whereas VMM commits its final pool afterward. CUDA allocator reservation/fragmentation and peak memory can consequently differ. Test startup and output speed again before selecting this mode.

The log's suggested `--kv-cache-memory=12257552139` is an estimate made before final VMM sizing, with a 150 MiB reserve ([gpu_worker.py:1173–1221](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu_worker.py#L1173)). It is **1,543,202,571 bytes larger** than 004's final logical pool. Do not substitute it under the 70 GB constraint or treat the displayed shortened flag as the canonical option.

## Capacity and physical memory are different quantities

004's hybrid groups use 80 target FP8 groups at block 128 and 5 draft BF16 groups at block 64. Each group's page occupies 262,144 bytes; groups consume a shared pool of block IDs. At chunk 1024, PP1 async scheduling allows 2048 in-flight tokens. Using the pinned full/sliding admission formula gives:

| Group | Count | Blocks per group per request | Subtotal |
|---|---:|---:|---:|
| Target full |16|1024|16384|
| Target sliding1024 |64|25|1600|
| Draft full |1|2048|2048|
| Draft sliding4096 |4|97|388|
| Total |||**20420**|

Two requests need 40,840 logical blocks; the shared null block also remains unavailable. 004's 40,872 blocks leave 32 over that request bound, or 31 after the null block. Preserve the measured 40,872-block level as the initial portability target; do not trim toward the theoretical minimum. [`get_max_concurrency_for_kv_cache_config`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_utils.py#L1062) sums group requirements. The capacity log does not itself subtract the null block. See [FP8-KV-AND-DRAFT.md](FP8-KV-AND-DRAFT.md) for window/lookahead derivation.

VMM physical commitment is [`sum(ceil(blocks × segment_stride / granule) × granule)`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L305). [`granule_size`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/extensible_tensor.py#L23) uses the driver's granularity, floored at 2 MiB and rounded to a driver multiple. [`blocks_within`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L313) reduces block count until physically rounded segments fit. Segment padding may increase virtual address reservation without increasing committed pages.

004 logs LBNHC and one-layer groups with equal pages. If the reconstructed backing is a single 262,144-byte-stride segment and its driver granule is 2 MiB, 40,872 blocks divide evenly into 5109 granules, so physical and logical bytes coincide. That is a conditional source calculation; the saved log does not expose the granule/segment fields to prove it. Record `num_committed_blocks`, `bytes_per_block`, `segment_strides`, `buffer.granularity`, `physical_bytes` and Torch reserved/allocated bytes in a future owned worker snapshot. Do not multiply 40,872 by 85 layers: the groups share the pool.

## Bounded portability trial, to be run by the primary later

1. On an idle destination, record GPU UUID/model/SM, driver, `nvmlDeviceGetMemoryInfo` total/free/used, `torch.accelerator.get_memory_info` total/free, and device-properties total, all as integers with timestamps. Map NVML UUID to the CUDA-visible device explicitly. Record ECC/MIG/display state if exposed. An inventory process may itself create a small CUDA context; exit it before serving and do not confuse its free-memory reading with the server's startup snapshot.
2. Preserve 004's exact pins, target/draft dtypes, max-model-len 131072, max-num-seqs 2, chunk 1024, graph capture sizes [1,2,8,16], DFlash 7, hybrid manager, parsers and feature settings. Create a new immutable candidate config. For the first candidate keep VMM and derive the fraction from `B_source / D_destination` using exact values. Do not silently lower context, concurrency or the budget to make startup pass.
3. Run under the existing continuous whole-device guard at 70,000,000,000 bytes. Record startup/warmup maximum, final pool blocks and group-aware capacity. If fewer than 40,872 blocks remain, or startup/backend/graph behavior changes, the trial has not reproduced the reference. Diagnose the change before admitting traffic. The two-request test remains mandatory even if the rounded log says 2.00×.
4. Run the existing distinct-context capacity fixture, verify overlapping decode/running=2 and no preemptions, then run natural long reasoning, code, general output, tool loops and constrained output at concurrency 1 and 2. Keep quality checks separate from capacity. Compare unprofiled output TPS; retain all failures and sample peaks. A request killed after exceeding 70 GB is a rejected configuration, not successful ceiling enforcement.
5. Only as a separate candidate, test explicit `--kv-cache-memory-bytes 10714349568` with VMM disabled/default resolution. Revalidate physical reservation, startup peaks, final block geometry, features, two-context concurrency and output speed. Select it if that evidence supports a more reproducible deployment without a speed regression. Do not assume switching allocator paths is free.

**Limits of either recipe:** vLLM's VMM finalizer sets its Torch allocator limit from physical free memory, not the requested budget ([extensible_kv_cache.py:683–691](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/extensible_kv_cache.py#L683)); 004 logs a possible 83.63 GiB Torch reservation. Explicit KV bytes also leave non-KV growth uncapped. The current guard is sampled observation plus termination and can miss very short peaks. A strict pre-allocation whole-device cap has not been validated. [MEMORY-CAP-CONTROLS.md](MEMORY-CAP-CONTROLS.md) documents opt-in Torch-only controls and their excluded allocations; do not activate them without a separate trial.

A 68.416 GB observed peak on this 96 GB card is evidence that the tested workload fits the user's byte ceiling. It is not proof of 72 GB card reliability, availability of the same memory, or equal speed. Future deployment must validate the actual device; memory bandwidth, compute resources, power limit and backend workspaces can all change while SM remains 120.

The source/evidence checksums are in [portable-memory-source-manifest.json](portable-memory-source-manifest.json). Calculator arithmetic was checked against the source device, both hypothetical totals above, 1000 deterministic capacity samples, and invalid/insufficient-capacity inputs; this is CPU validation only.
