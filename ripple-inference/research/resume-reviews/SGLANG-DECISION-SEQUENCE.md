# Bounded SGLang decision sequence

Use the already pinned SGLang 0.5.19 environment and quant-aware Ripple adapter. The validated SGLang003 baseline meets the basic feature tuple; its draft-FP8 and prefix-enabled derivatives remain **source/CPU validated, runtime unverified**. A failed derivative does not invalidate run003. Primary owns every deployment, GPU run and rollback.

## Minimal operational order

1. Preserve the current validated vLLM run and its complete input epoch. Use its plan003 prepared cases as the reference; do not regenerate different messages or raise output caps for just one engine. Freeze each SGLang candidate's wrapper, vendor files and configuration before startup under the continuous 70,000,000,000-byte guard.
2. Start isolated `candidate-sglang-draft-fp8-001`. It changes only the draft quantization recipe from `unquant` to `w8a8_fp8`; target Red Hat compressed-tensors remains unchanged. Require actual method/weight-scale geometry, target tensor coverage, FP8 target/draft KV, graph capture/replay and selector-folding evidence. Then run the four feature smokes and one correct natural scheduling case. A flag or successful load alone is insufficient. Retain the supported full-QKV fallback; do not combine an experimental KV-only patch, compile flag, page change or prefix change with this first control.
3. Use the three short groups below as an early speed screen. If they fail quality, cap out, or clearly regress, preserve that result and stop this derivative. If useful or inconclusive, finish the two remaining groups and the separate strict dual-near128K capacity check. Run the existing strict stream auditor and matrix reporter. Treat an absent SGLang retraction counter as unverified/conditional, not numeric zero.
4. Only after the FP8 derivative is viable, test `candidate-sglang-prefix-fp8-001` for warm-prefix value. It enables radix with `--swa-full-tokens-ratio 0.032` and retains static fraction 0.62. Require startup readback of `UnifiedRadixCache` FULL+SWA, **at least 262400 actual full slots**, expected 8396 SWA slots at page size 1, and the expected draft geometry. If profiling resolves fewer slots or the guard trips, reject the candidate even if the requested token cap was 262400.
5. With prefix mode working, compare one long cold pair against immediate exact-payload replay, and verify actual cache hits, natural answers and both lanes' evidence. Keep cold and warm labels separate. Then exercise real tool continuation. The current new cold/warm helper is vLLM-only; its review cannot certify SGLang orchestration. SGLang's reviewed idle `/flush_cache` has broader allocator/draft/grammar effects than vLLM's prefix reset; retain that protocol distinction.

The BF16 prefix candidate at fraction 0.64 is a separately staged fallback if FP8 draft quality or performance fails. Do not remove `--disable-radix-cache` alone: that selects a different allocator sizing path. The default ratio 0.8 would greatly reduce actual full-context capacity within this budget. Even ratio 0.032 with the BF16 reference at 0.62 profiles only about 221534 full tokens under the recorded approximate budget. The 0.64 proposal is feasibility arithmetic, not measured fit or a memory optimization reward.

## Smallest informative matched speed subset

Use the existing plan003 stages and payloads, unchanged:

| Order | Stage | What it resolves |
|---|---|---|
| 1 | `reasoning-short-c1` | Natural single-stream reasoning TPS and whole-request acceptance |
| 2 | `reasoning-short-c2` | Aggregate reasoning throughput and overlapping generation |
| 3 | `coding-short-c2` | A different output distribution with executable correctness |
| 4 | `reasoning-128k-c2` | Long-KV output speed and the attention-pressure regime |
| 5 | `general-short-c2` | General-output behavior with the same 8192-token cap on both engines |

These five groups contain nine requests. The first three are an early triage subset, not an overall engine winner. All required quality, memory, strict cumulative-token, cache-state and overlap gates still apply. Reasoning uses the conservative reasoning interior; general/code use post-first-burst output, including any reasoning. Do not discard failures or turn an unqualified group into a speed advantage. Check large natural output-length differences before interpreting rates. Repeat any apparent decisive gain with unchanged inputs and reversed run order before committing substantial work to that engine.

For promotion, complete the remaining plan003 groups, real multi-turn agentic/tool workloads and held-out long retrieval. The padded long scheduling case places the actual task at the end and does not establish retrieval across the archive. The separate frozen held-out pair must remain unused until selection. Capacity stress with forced output also does not establish long-context quality.

Continue SGLang investment when it passes requirements and demonstrates a useful matched output-TPS advantage in a priority workload, or a bounded profile identifies a concrete remaining bottleneck whose achievable improvement could close the measured gap. A TTFT improvement alone is insufficient for the user's output-speed objective. If it remains dominated, retain run003 as a compatible fallback and spend remaining effort on the stronger validated engine. No universal cutoff or engine ranking is inferred from historical runs with different cache labels.

## Source-supported dependencies and limits

- The online W8A8 recipe applies to supported draft backbone linears. FC, convolution projection and selector coverage differs from vLLM's recipe; do not call the two drafts bitwise-identical quantization. Quantized QKV disables the raw-weight KV helper and can compute unused Q; its net cost needs runtime measurement.
- Prefix caching changes the pool configurator. The ratio branch includes draft bytes omitted by the disabled-radix chunk-cap sizing branch. `max_total_tokens` is an upper bound, not guaranteed allocation.
- The existing compile-only candidate is separate. Older draft audit prose prioritizes it, while newer prefix staging prioritizes isolated FP8. For this resumed FP8/prefix investigation, use the order above; add compile only after an SGLang trace identifies worthwhile fusion/dispatch cost. vLLM's profile percentages are not an SGLang profile.
- The optional new FP8 KV-only projection candidate is a distinct experiment pending independent review, numerical checks and capture/replay validation. It must not silently replace the stock FP8 control.

Reviewed local sources under canonical `outputs/vllm-ripple/ripple-inference/`: `compatibility/PREFIX-CACHE-COMPATIBILITY.md`, `compatibility/sglang-prefix-candidates-v001/{README.md,pool-budget-source-check.json}`, `compatibility/draft-fp8-projection-audit/{SGLANG-DRAFT-FP8.md,sglang-draft-fp8-001/README.md}`, `compatibility/sglang-profile-001/README.md`, and `matrix-plan-003/matrix.json`. This document is an execution proposal; no runtime capability or performance claim was added by this review.
