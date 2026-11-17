# Resumed experiment review

Reviewed locally against vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`. No remote operation, GPU execution, canonical-repository edit or deployment was performed by this reviewer.

## Exact-prompt cold/replay controller

**Cleared for the primary agent's controlled trial**, revision `replay_long_pair.py` SHA256 `b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177` in `outputs/benchmark/resume-analysis-v001`.

The prior revision could miss a cache-counter reset when an intermediate scrape fell below the pre-replay value and the final scrape recovered above it. A concrete 120 → 110 → 140 query-counter sequence incorrectly qualified. The revised code checks coverage and monotonicity across every consecutive cold and warm snapshot. The regression covers recovered decreases in both stages. All nine replay CPU tests passed independently, including the actual frozen strict-validator CLI on both synthetic stages.

One cold controller reset precedes the cold stage. The warm stage replays exactly the same effective request payloads without a reset. Source, tokenizer, prepared-role identities, strict natural-completion/quality gates, memory evidence and process continuity remain required. Failed cold validation prevents the replay. The helper does not alter server lifecycle.

This proves an exact-prompt replay experiment with aggregate hit evidence when present. It does not prove that both individual prefixes were retained or fully cached. Zero observed hits are explicitly reported as such, rather than called a successful cache hit. Counter increases after the workload returns are identified as delayed-update/intervening-traffic ambiguity. Exclusive workload ownership remains necessary. See `CACHE-EVIDENCE-NOTE.md` for the separately frozen launch flag needed to expose per-request cache details.

## Optional FP8 draft context projection

**No source-review blocker to a guarded GPU trial**, additive `candidate.patch` SHA256 `ef292cfb65949ab7a5aa68dfbf46a0787b6f32fcd1fcb7c5a568095b72083685` in `outputs/compatibility/draft-fp8-integration-v001`. This is not runtime clearance or promotion. All seven candidate CPU tests passed independently; they deliberately do not import Torch or establish numerical correctness.

The exact model-loader path processes quantization methods before the child-first model post-load traversal. The plugin calls the original Ripple draft root hook, then derives and validates the module before the model is returned for serving compilation/capture. General-plugin import remains standard-library-only; registration errors occur inside the callable, outside vLLM's entry-point import exception handler. The launcher also registers explicitly. Repeated post-load and weight reload are rejected.

For each of the five exact online-PTPC/CUTLASS FP8 QKV projections, the candidate copies only the existing K/V output rows `[10240:12288]` and their per-channel FP32 scales. The concatenated column-major weight is `[5120,10240]`; layer order is K0,V0,…,K4,V4. It creates a new CUTLASS kernel with the correct logical output width, preserves the same dynamic per-token activation quantizer and compares copied FP8 bytes/scales exactly. Both dimensions are multiples of the kernel's 16-element padding alignment. Added persistent buffers are 52,469,760 bytes. The full original QKV modules remain for draft-query computation; target code is unchanged.

The mandatory startup gate compares original and candidate eager results at varied row counts, zero/outlier inputs, two CUDA-graph sizes with changed replay inputs, K/V reshape, production grouped K normalization and distant in-range RoPE/NoPE. A private generator preserves global RNG. The rtol/atol 1/64 and NRMSE 1/256 limits are provisional engineering tolerances, not evidence of unchanged model quality. Startup allocations and complete serving graphs still need whole-device memory measurement.

Required operational gates: fresh VLLM/Torch compilation cache scopes; unchanged model/environment locks; exact worker report `passed:true` and expected buffer bytes; the existing 70e9 guard throughout startup; full serving graph capture; existing tool/schema/reasoning probes; correct natural tasks; independent near-128K C2 capacity; then clean matched output-TPS evidence against the unmodified FP8-draft control. Projection-only CUDA capture does not validate complete serving graphs or KV writes. No tolerances should be relaxed merely to admit a failing trial.

The reviewed plugin intentionally permits only width 7 and two sequence slots. A width-15 experiment must use the unmodified FP8 control, or a separately reviewed plugin revision; do not bypass this guard or combine changes in the first experiment.

Independent CPU log: `reviewed-cpu-tests.txt` (16 tests total). Primary source anchors: `vllm/model_executor/model_loader/utils.py:152`, `weight_utils.py:1492`, `models/qwen3_dflash.py:691`, `models/ricursive_dflash2.py:38`, `layers/quantization/online/fp8.py:422`, `kernels/linear/scaled_mm/cutlass.py:153`, and `vllm/plugins/__init__.py:77`.
