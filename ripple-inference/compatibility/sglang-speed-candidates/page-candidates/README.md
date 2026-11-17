# FlashInfer allocation-page trials from SGLang 003

**Verdict:** sizes 64 and 128 have source-supported allocation, SWA, DFlash reserve, compact-cache, and Triton draft paths in the exact pin. They are runtime-unverified. The failed XQA 004 trial changed the attention backend as well as the page size; its corruption does not establish that a page-only change fails. Preserve the valid 003 control.

These are lower-priority candidates. In this pinned SGLang implementation, the original FlashInfer backend passes a literal **kernel page size 1** to both decode and paged-prefill planning. It materializes token-slot indices, including when the canonical table uses pages. Consequently, `--page-size 64` does **not** turn this target attention path into FlashInfer kernels operating on 64-token pages. Any gain must come from allocation, index-table handling, or the draft path. If the profile shows target attention arithmetic dominating, a page-only trial has a weaker rationale than an attention-kernel change; no such kernel change is bundled here.

The isolated launcher under `bundle/` derives from the exact historical 003 bytes. It adds only optional `--page-size {1,64, 128}`. Default omission reproduces 003's argv, apart from the identical template's directory. `proposal-sglang-flashinfer-page64.json` and `proposal-sglang-flashinfer-page128.json` add the corresponding flag and preserve target `flashinfer`, draft `triton`, both FP8 KV caches, width 8, graphs, chunk 1024, and maximum running requests 3 for the actual two-request test. No compile or GEMM changes are combined. Six CPU checks passed; see `local-validation.json`. The historical wrapper and earlier candidate bundle remain unchanged.

Use the original NHD cache environment. Do not carry over `SGLANG_USE_HND_KVCACHE`, backend, page-layout, or other overrides from XQA 004. This variable defaults false. Keep `SGLANG_FLASHINFER_USE_PAGED=1` as in the 003 launcher; that flag and the allocator page size do not change the literal page-size argument described above.

## Capacity and padding

For unchanged 003 parameters, the source SWA cap is

`ceil_to_page(3 × (1023 + 128×8 + page_size + 16) + 2×1024 + page_size)`.

Here 1023 is the vendor's left-window size (`config.sliding_window - 1`), 128 is the default eviction interval, 8 is DFlash verify width, 16 is the two-block reserve, and 3 is the configured scheduler request limit. This reproduces the archived 003 SWA allocation of 8241 tokens.

| Allocator page size | Full target/draft pool tokens each | SWA pool tokens | Extra KV tensor bytes vs 003 | Request-table extra slots | Max compact draft visible length |
|---|---:|---:|---:|---:|---:|
| 1, valid 003 | 262400 | 8241 | 0 | 16 | 16384 |
| 64 | 262400 | 8512 | 46,487,552 | 79 | 16447 |
| 128 | 262400 | 8832 | 99,571,712 | 143 | 16511 |

The byte calculation includes the physical dummy page in all three FP8 NHD pools: 16 full target layers at 32768 bytes/token collectively, 64 SWA layers at 131072 bytes/token, and 5 draft layers at 10240 bytes/token. It excludes extra metadata, compile/kernel workspaces, graph pools, and other runtime allocations. The draft's physical pool remains 262400 tokens; a 16K compact visible window does not reduce that allocation. These estimates are not whole-device peak or runtime-capacity proofs.

DFLASH's next allocation rounds `committed_length + 16` upward to a page boundary. Two requests conservatively reserving beyond a 131072-token committed length require 262272 slots at page 64 and 262400 at page 128. Page 128 therefore consumes the entire configured full-pool budget in that bound; it has no spare full page for another live request. Page 64 is the preferred first trial if the profile justifies testing. Keep the whole-device 70,000,000,000-byte guard and repeat the real two-request near-limit test; static arithmetic does not prove absence of retractions or SWA admission failures.

The pinned code already accounts for the extra rows: `get_req_to_token_extra_context_len` adds reserve plus `page_size - 1`, and the unmodified vendor adapter also performs an early DFlash table-width check. Compact draft cache rebuilding keeps up to `page_size - 1` additional left tokens to align the suffix; host planning uses a conservative `window + page_size` envelope. The Triton draft backend receives the actual allocator page size. These existing paths support a bounded smoke trial without a port.

## Runtime gate

Only the primary agent may run these proposals. Start with page 64, after a profile indicating allocator or index-handling cost. Confirm resolved target/draft backends, dtype, page size, pool sizes, graph capture, and load coverage. Run ordinary/schema/tool/multi-turn and explicit reasoning+schema smokes. Then one correct natural schedule and the two independent near 128K requests, including page-boundary crossings and normal completion. Record actual speculation, guard peak, overlap, and conditional retraction evidence. Do not promote based on a faster incorrect response or a profiled TPS sample. Try 128 only if 64 is promising and capacity remains qualified.

Primary source links, all SGLang commit `0bcd822377da7b5718e674eaf9c870d349424dd1`:

- [FlashInfer decode plan](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/flashinfer_backend.py#L1788), [prefill plan](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/flashinfer_backend.py#L2307), and [page-table expansion](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/flashinfer_backend.py#L1748).
- [Explicit page value preserved by default resolver](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/arg_groups/overrides.py#L1377), [SWA allocator uses paged suballocators](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/allocator/swa.py#L43), [SWA cap formula](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/pool_configurator.py#L647).
- [DFlash aligned reserve](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/dflash_info_v2.py#L141), [request-table headroom](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/mem_cache/allocation_sizing.py#L83), [compact-cache alignment](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/dflash_worker_v2.py#L772), [Triton page specialization](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/triton_backend.py#L209).
- [Unmodified vendor table-reserve guard](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/model.py#L608).

`source-evidence.json` pins the local source and artifact bytes. No remote changes, model changes, or GPU execution were performed for this audit.
