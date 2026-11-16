# SGLang two-request SWA capacity audit

Source pin: SGLang `0bcd822377da7b5718e674eaf9c870d349424dd1` / 0.5.19. Vendor Ripple adapter `6a2221d3a54e5b364249b7eeccc1d98807666c09`. Runtime002 observations were supplied by the primary agent: full pool262400 slots, target SWA8225, target and draft FP8 KV, chunk2048, max-running2, radix disabled, two near128K requests failed with one aborted by decode retraction, peak69.191GB. This audit made no GPU or server changes.

**The error is a logical KV-slot shortage, not proof of CUDA OOM.** The selected fixed SWA pool is a plausible bottleneck during the overlap transition from prefill to decode. A minimal configuration-only candidate is `--max-running-requests 3`, retaining `--max-total-tokens 262400`, and testing exactly two requests. It increases the computed SWA pool to10289 slots; it does not inherently increase full-pool capacity. Its runtime success remains unverified.

The user has clarified that **output tokens/second is the optimization objective; 70,000,000,000 bytes is a constraint**. Do not minimize memory further once the configuration reliably fits. The primary has selected the max-running3 candidate and is enabling graphs for a fair throughput comparison. Graphs are a separate change and require their own measured memory/runtime evidence.

## Exact fixed-cap formula

[`SWAChunkCapPoolConfigurator`, lines642–707](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L642) applies when all of these hold: hybrid full+sliding attention, explicit maximum running requests, explicit chunked prefill, and radix disabled. Its ratio setting is ignored.

The [vendor adapter](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/model.py#L422) reports the sliding-window left reach as1023 for the checkpoint's1024 window. The [eviction interval default](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/environ.py#L637) is128. With draft8, page1 and overlap:

```text
trailing/request = 1023 + 128 × 8 + 1 = 2048 slots
decode reserve   = 2 × max(draft8, topk×steps) = 16 slots
per request      = 2064 slots
SWA cap(N)       = N × 2064 + 2 × chunk2048 + page1
SWA cap(2)       = 8225
SWA cap(3)       = 10289
```

The [decode allocation helper](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/allocation_sizing.py#L17) and [double-buffer reserve](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/allocation_sizing.py#L48) define the speculative term. Recompute if page size, draft width, overlap, eviction interval or chunk size changes.

The extra request contributes **2064**, not1048, SWA slots. For64 target sliding layers, 8 KV heads, dimension128 and FP8 K/V:

```text
bytes/SWA slot = 64 × 2 × 8 × 128 × 1 = 131072
extra payload = 2064 × 131072 = 270,532,608 bytes
```

Additional request-table/graph/workspace changes are separate. This payload estimate does not predict whole-device peak. With only two actual requests the larger configured limit is reserve headroom; it is not evidence that three full128K requests fit.

## What the failure message means

[`Scheduler.update_running_batch`, line3869](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler.py#L3869) checks decode capacity and retracts/aborts requests when it fails. [`ScheduleBatch.check_decode_mem`, line3019](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/schedule_batch.py#L3019) calculates the next speculative allocation and delegates to the allocator. The [base capacity gate](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/allocator/base.py#L69) tries cache eviction and compares available slots with required slots. The [SWA allocator](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/allocator/swa.py#L116) reports the minimum of free full and free SWA slots.

Therefore `#new_tokens_gained:5087` is the change in that minimum after requests are released; it is neither bytes nor proof that the full pool was exhausted. The [last-request abort](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/schedule_batch.py#L3083) concerns the current decode batch. It does not mean all requests/pending prefill state elsewhere in the scheduler have disappeared.

The [chunk cache's eviction hook](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/chunk_cache.py#L135) does nothing. Current-request window retirement occurs through [`eagle_prepare_for_decode`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/eagle_utils.py#L929) and [`maybe_evict_swa`, line3578](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/schedule_batch.py#L3578). Retirement deliberately waits on initial decode/prefill iterations to protect overlapped work. This ordering supports a transition-headroom hypothesis; it does not prove a specific implementation bug. To diagnose another failure, preserve separate `full_available_size()`, `swa_available_size()`, required decode slots, committed/allocated request lengths and request transition indices.

## Full-pool cap remains conditional on profiling

The [fixed-cap token-constraint path](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L740) keeps SWA at its cap and applies the constrained maximum to the full pool. However, [`_apply_token_constraints`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/kv_cache_configurator.py#L2075) takes the **minimum** of profiled capacity and the user limit. Thus `--max-total-tokens 262400` cannot force262400 if profiling supports fewer slots.

Increasing SWA by2064 slots costs the chunk-cap profiler the equivalent of8256 target full slots at32768 bytes/full slot. The old unconstrained profiled capacity must have at least that slack for the final full pool to remain262400. Verify the actual allocation log; never infer it from the flag. The specialized profiler also omits the inherited DFlash additive cell cost, as detailed in `../compatibility/sglang-draft-memory.md`; monitor total GPU memory including the separately allocated draft.

## Ratio-based alternative if the minimal candidate fails

Enabling radix makes the fixed-cap configurator inapplicable and selects [`HybridSWAPoolConfigurator`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L1048). Proposed bounded alternative:

```text
remove --disable-radix-cache
--max-running-requests 2
--max-total-tokens 262400
--swa-full-tokens-ratio 0.04
--mem-fraction-static 0.65
```

At page1 and full capacity262400, the ratio gives10496 SWA slots:2271 more than002, adding297,664,512 target-cache bytes. The hybrid [cell-size calculation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L552) includes DFlash's additive cache cost; unlike the chunk-cap path it budgets both target and draft. Its [pool solver](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L586) still obeys the profiled upper bound. Static0.65 is a proposal to supply enough budget, not proof of262400 slots or a total-memory cap.

Radix adds a real [SWA LRU eviction path](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/swa_radix_cache.py#L608), but locked/in-flight state remains protected. This changes more behavior than the max-running3 diagnostic, including prefix reuse, cache ownership and admission/eviction. Do not claim it is safer or faster without runtime evidence. Capacity validation must use distinct prefixes; benchmark cold and warm prefix cases separately.

## Bounded decision

Run the selected max-running3 candidate under the whole-device70GB guard, confirm the intended pools and then repeat two independent near-limit requests with generation reserved. Require both to advance concurrently, with no retraction/abort and correct retrieval. Keep graphs' speed/memory effects explicit. If it passes, proceed directly to output-throughput measurements. If it fails with SWA exhaustion despite the extra reserve, try the ratio-based hybrid route as one separate candidate; if the full pool shrinks below the required capacity or memory exceeds70GB, that configuration fails the gate. Do not write an allocator/model port within this bounded trial.

Cached originals used: `outputs/compatibility/evidence/sgl0519*` plus `work/reference-build/sglang-pair-capacity/`; all links above pin the exact engine revision. No claim here upgrades source support to runtime success.
