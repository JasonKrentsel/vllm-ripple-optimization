# vLLM DFlash control: reasoning-only output speed

The matched scheduling task passed its independent correctness oracle with DFlash enabled and disabled. The enabled configuration delivered **93.2414 reasoning tokens/s versus 29.3955 without speculation: 3.17197× observed throughput**. The first reasoning window reaching 512 tokens measured 99.9596 versus 29.4500 TPS, or 3.39422×. This is one task and one trial per configuration, not a universal speedup claim.

| Task | DFlash | Correctness | Reasoning-interior tokens | Interior seconds | Interior TPS | Total output tokens |
|---|---|---|---:|---:|---:|---:|
| Scheduling | Off, 006 | Pass | 5,479 | 186.3894 | 29.3955 | 5,522 |
| Scheduling | On, 005 | Pass | 5,171 | 55.4582 | 93.2414 | 5,226 |
| Assignment | Off, 006 | Inconclusive: capped | 16,378 | 559.0810 | 29.2945 | 16,384 |
| Assignment | On, 005 | Inconclusive: capped | 16,373 | 145.7350 | 112.3478 | 16,384 |

The scheduling outputs differ in length and valid schedule witness. Full-interval measurements therefore cover different natural reasoning paths. The first-window comparison uses actual observed 513 tokens with DFlash and 512 without it; endpoints were not interpolated. Prefill, final-answer output, and ambiguous reasoning boundary bursts are excluded. Both assignment answers reached the 16,384-token cap without a final answer. Their raw 3.83511× ratio is diagnostic and does not qualify as successful reasoning performance.

## Matched controls and limits

Frozen comparator v002 reports no input/control mismatch. Prepared messages, actual requests, temperature 0, context/output limits, tokenizer files, measurement code, cache label, and model-manifest identity match. The recorded serving commands use the same target, target FP8 KV, concurrency limit, prefill chunk, graph settings, and environment. The control removes the DFlash speculative configuration and its per-request statistics flag. Removing the draft also changes the memory allocation available to the KV allocator; this is a deployable speculation-on/off comparison rather than an isolated kernel timing experiment.

The comparator marks scheduling `qualified`; assignment is retained as `matched_not_qualified`. Consequently the combined run exits nonzero and reports `all_pairs_qualified=false`, while the scheduling pair's qualified ratio remains valid. No failed case was dropped.

Both speed runs passed complete sampled NVML `total-free` memory evidence: **67,984,228,352 bytes** without speculation and **67,664,019,456 bytes** with it. Both are below 70,000,000,000 bytes. Memory is a constraint, not a ranking score. This result is concurrency one with a 268-token scheduling prompt, not a measurement of two simultaneous 128K requests.

## Cache and speculation evidence

Control 006's full metrics show prefix-hit count 192 before and after reasoning: zero observed hit delta. Query tokens increase 616→1,192, exactly 576, matching the 308+268 prompt tokens. Before/after snapshots retain the same process identities/start times; preemptions remain zero. Thus there is direct evidence of no reused prefix tokens during this control's reasoning workload.

The 005 post-reasoning-plus-capacity snapshot records 128 lifetime prefix-hit tokens and 259,175 queried tokens. Without a pre-reasoning full snapshot, those hits cannot be assigned to individual requests. Do not describe both runs as proven cache-cold. The matched cache setting and labels pass the comparator, and the reported reasoning intervals exclude prefill, but exact per-request cache equivalence remains a limitation. This evidence also does not resolve the earlier SGLang/vLLM cache-label mismatch.

For the successful DFlash scheduling request, whole-request metrics report 1,317 verification rounds, 9,219 proposed and verified draft tokens, and 3,909 accepted drafts: 42.4016% acceptance, with mean accepted length including bonus 3.96811. These are **whole-request counters**, including the final answer. No phase-scoped acceptance statistic is available, so none is attributed specifically to reasoning or its windows. The control records speculative statistics as unavailable, consistent with its speculation-disabled launch; absent statistics are not fabricated zeros.

The off-control's 1,024-token windows are steady: scheduling p10/median/p90 are 29.365/29.397/29.438 TPS. Enabled scheduling varies more: 83.004/90.477/120.041 TPS. These are within-answer window percentiles, not independent-trial confidence bounds.

Artifacts: [frozen comparison](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/benchmark-design/COMPARISON-VLLM006-005/comparison.md), [exact JSON](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/benchmark-design/COMPARISON-VLLM006-005/comparison.json), [window CSV](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/benchmark-design/COMPARISON-VLLM006-005/reasoning-windows.csv). Sources are the preserved 005/006 `reasoning-v2-speed-c1/` directories, launch configurations, and full-metrics snapshots. No GPU work or repository changes were performed for this analysis.
