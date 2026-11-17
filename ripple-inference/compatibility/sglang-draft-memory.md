# SGLang draft KV allocation audit

Source pin: SGLang 0.5.19 / `0bcd822377da7b5718e674eaf9c870d349424dd1`; vendor adapter `6a2221d3a54e5b364249b7eeccc1d98807666c09`. Source findings only; runtime allocation observations below were supplied by the primary agent. No remote changes or allocation patches were made.

## Finding and immediate candidate

The primary agent reports a successful model load, 262,400 full-attention slots, 8,225 target SWA slots, approximately 5 GiB of BF16 draft KV, and about 69.617 billion bytes of device memory before inference. The main avoidable allocation is the draft KV dtype, not an oversized target SWA pool.

**There is no independent compact draft-pool capacity flag in this pinned implementation.** `--speculative-draft-window-size 16384` limits the draft's attention window and builds a compact request-to-token table, but that table still references the target allocator's global KV indices. It does not reduce the physical draft pool to two times the window. [DFlash allocation contract](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/dflash_worker_v2.py#L437).

An existing configuration-only candidate is:

```text
--speculative-draft-kv-cache-dtype fp8_e4m3
--speculative-draft-attention-backend triton
--speculative-draft-window-size 16384
```

Keep the target FP8 KV, exact target/draft weights, context and concurrency limits unchanged. This quantizes **draft KV only**, not draft weights. It should save about **2,686,976,000 bytes / 2.50244 GiB** of draft-cache payload at the recorded capacity. That estimate is not a measured whole-device peak or a promise of throughput improvement. Compare acceptance and successful task speed against BF16 draft KV and validate actual cache dtype and memory.

## Why a smaller draft slot count is unsafe

The scheduler passes the target `MemoryPoolConfig`, request table, and allocator to the draft. DFlash's windowed path replaces only the request table; it forwards the same allocator and capacity configuration. The cache configurator requires the supplied configuration for speculative draft workers and derives their capacity from it. Physical slot IDs can therefore be high even when a request references only its latest 16K tokens. Shrinking the draft storage to 32K slots in a wrapper would violate this contract and risk out-of-bounds accesses. A proper independent compact allocator would be an implementation change, outside this bounded configuration audit. [Scheduler pool wiring](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler.py#L1026), [draft configuration and sizes](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/kv_cache_configurator.py#L296).

The vendor `_patch_draft_cache_reserve()` expands request-table row headroom and checks the two-block decode reserve. It protects address-table bounds near maximum context; it neither allocates a separate compact KV index space nor shrinks the physical KV pool. [Vendor reserve patch](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/model.py#L608).

## Exact cache arithmetic and FP8 path

This draft has five layers, eight KV heads and head dimension 128. At one GPU:

```text
BF16 bytes per slot = 5 layers * 2(K,V) * 8 heads * 128 elements * 2 bytes
                    = 20,480
FP8 bytes per slot  = 10,240

262,400-slot BF16 payload = 5,373,952,000 bytes = 5.0048828125 GiB
262,400-slot FP8 payload  = 2,686,976,000 bytes = 2.50244140625 GiB
```

Actual pools add padding and ancillary buffers. The CLI help's five-layer BF16 example of 10,240 bytes per token is not this checkpoint's geometry. Use the checkpoint's eight KV heads rather than that illustrative example. [Pinned draft configuration](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/config.json), [draft dtype flag](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/server_args.py#L2194).

The dtype resolver explicitly honors the draft override. Its FA4 branch forces unquantized compute dtype, so retain Triton for an FP8 candidate. Triton forwards cache descales into its attention kernels. DFlash's per-layer context-KV append passes scales into pool setters, whose dtype conversion supports this lower-precision pool. These establish a source-supported path, not a runtime guarantee for every DFlash2 shape. No calibrated draft KV scales have been established by this audit; record the actual scale source. [Dtype resolution](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/kv_cache_dtype.py#L21), [Triton extend](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/triton_backend.py#L1455), [cache conversion](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/memory_pool.py#L2759).

## Static-fraction budgeting gap

The ordinary hybrid-pool configurator adds a DFlash-specific per-token cache cost when calculating memory capacity. However, the specialized `SWAChunkCapPoolConfigurator.calculate_pool_sizes()` computes its full-pool per-token cost without the inherited `_draft_cell_size`. This specialized path applies when radix caching is disabled, concurrency and chunked-prefill size are explicit, and the model has SWA plus full layers. It can therefore budget target pools within the static allocation fraction while the separately allocated draft pool adds more memory afterward. This source discrepancy is consistent with the reported footprint; it was not patched. [Ordinary hybrid accounting](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L552), [specialized calculation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L709).

`--max-total-tokens` is an upper bound, not a way to independently limit draft storage. Lowering it below the capacity required for two independent 128K requests would relax the task. Keep explicit capacity plus whole-device telemetry; neither the static fraction nor a target-only pool estimate proves the 70,000,000,000-byte ceiling.

## Target SWA formula, for reference

The selected SWA chunk-cap path ignores the ratio-based sizing policy. Consequently, `--swa-full-tokens-ratio .04` would not shrink this candidate's target pool. In overlap mode on a single worker, the source formula is:

```text
trailing = window + max(1, eviction_interval) * draft_block_slots + page_size
per_request = trailing + 2 * allocation_length_per_decode
SWA cap = align_up(per_request * max_running_requests
                   + 2 * chunked_prefill_size + page_size, page_size)
```

`allocation_length_per_decode` accounts for configured speculative width and page alignment. Non-overlap mode uses one prefill chunk in flight and a different decode reservation. This formula includes pending prefill chunks and speculative overlap, so two bare sliding windows are not a sufficient physical-pool estimate. Use resolved runtime values to reproduce the reported 8,225 slots; do not infer an eviction interval from that count alone. [SWA cap and applicability](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L642), [decode allocation bound](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/allocation_sizing.py#L17).

Recommended next action for the primary agent: preserve SGLang001 evidence, create a distinct FP8-draft candidate using the existing flag, verify reduced draft allocation and scale metadata, then run short functional/reasoning-schema probes before long concurrent capacity and speed tests. Do not claim BF16/FP8 draft equivalence without measuring acceptance, output quality, and latency.
