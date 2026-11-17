# Chunk 2048: feasible, with mixed throughput results

019 passes the recorded feature checks, seven observed speed conditions and the strict dual-128K capacity audit under the memory ceiling. It improves the two observed long-pair aggregate rates, but changes natural output trajectories; general C2 regresses. Keep 016 as the default reference while finishing the remaining controls and held-out gates. These single trials do not establish a universal winner.

The sole serving-command difference is `--max-num-batched-tokens 1024 → 2048`; the environments match. All **11 corresponding request files are byte-identical**. All three C1 reasoning/final outputs match exactly, as does coding C2 lane 0. Every long-pair reasoning output differs. Final answers pass the saved validators; matching final answers alone does not mean matching generation work.

| Condition | 016 primary TPS | 019 primary TPS | Change | Completion tokens 016 → 019 |
|---|---:|---:|---:|---|
| Coding C1 | 114.880 | 115.323 | +0.39% | 6180 → 6180 |
| General C1 | 171.597 | 171.474 | −0.07% | 5249 → 5249 |
| Reasoning C1 | 96.652 | 97.191 | +0.56% | 5226 → 5226 |
| Coding C2 | 202.583 | 204.017 | +0.71% | 5287/6984 → 5287/6345 |
| General C2 | 334.168 | 304.896 | −8.76% | 4980/5029 → 6297/4683 |
| Cold long reasoning C2 | 84.202 | 90.803 | +7.84% | 6563/2761 → 9758/3017 |
| Warm long reasoning C2 | 143.950 | 153.420 | +6.58% | 7024/4947 → 3442/3027 |

General/coding use cumulative output tokens after the first burst; reasoning uses the conservative interior reasoning block. C2 divides summed phase-token deltas by the union of active output intervals. These are measured output rates, not tokens divided by total request/task time or streaming-chunk estimates. The sub-1% C1 changes have no repetition-based uncertainty estimate.

## Why the C2 aggregates need qualification

| Condition | 016 lane TPS | 019 lane TPS | Both-span fraction 016 → 019 | Trailing one-span seconds 016 → 019 |
|---|---|---|---:|---:|
| Coding | 119.17 / 115.32 | 119.29 / 111.30 | 73.2% → 77.7% | 16.15 → 12.64 |
| General | 172.29 / 167.90 | 174.89 / 168.69 | 96.5% → 77.1% | 1.01 → 8.20 |
| Cold long reasoning | 89.99 / 41.80 | 90.46 / 43.48 | 25.3% → 25.7% | 44.68 → 71.35 |
| Warm long reasoning | 84.58 / 79.94 | 81.73 / 79.18 | 74.3% → 90.6% | 21.15 → 3.89 |

Warm aggregate TPS rises even though both full lane rates fall: outputs become shorter and better balanced, reducing the tail. General has the inverse pattern: both lane rates rise slightly while the unequal outputs lower aggregate TPS. Cold output grows substantially, changing the amount of later decoding relative to the earlier prefill interference. These are valid observed finite-workload results, not isolated evidence that kernels became faster or slower.

Strictly inside common overlap, the lane rates are coding **119.32/108.08 → 119.42/108.37**, general **172.48/167.10 → 169.44/168.87**, cold reasoning **72.87/82.47 → 77.32/75.91**, and warm reasoning **81.99/79.95 → 78.59/79.29**. These windows use actual counter observations, exclude ambiguous boundaries, and perform no interpolation. They do not replace the primary whole-interval rates or establish steady-state throughput.

Cold TTFT improves from **73.047/35.766 to 65.050/32.521 seconds**; lane 1 emits first in both runs. Warm TTFT is approximately 0.57 seconds versus 0.61 seconds. TTFT is supporting context, not the output-speed objective. Other-request prefill can stall a stream after its first output, so a reasoning-only denominator can still contain scheduling interference.

Secondary reasoning-only rates remain available for general/code: coding C1 **112.159→112.598**, general C1 **168.530→168.324**, coding C2 lanes **115.892/112.913→116.013/108.697**, and general C2 **169.519/164.507→172.668/165.059 TPS**. The JSON retains their first-512 windows and coverage. Whole-request proposed/verified/accepted/round counts stay separate; no phase-specific acceptance or speculation-on/off speedup is inferred.

## Capacity, cache and provenance

The offline capacity audit exactly reproduces the saved result: **128,992 and 128,991 input tokens, 2,048 generated tokens each, 17.945588 seconds of output overlap, 68 running-at-least-two samples inside that overlap, and zero measured preemptions**. Four saved smoke checks pass, including structured schemas and actual tool execution/follow-up. Final guard peak is **68,810,506,240 bytes** with normal exit, below 70,000,000,000. Memory is a constraint, not a ranking score; sampling remains weaker than an allocation-level proof.

Both replay sets have confirmed reset evidence, stable process identity and monotonic consecutive cache counters. Each warm group records **228,864 device cache hits for 229,087 queries**, with no external hits. Per-lane cached counts remain unavailable, so aggregate hits do not prove each lane was fully cached. Cold/warm labels are kept distinct. The generic matrix reporter cannot discover the replay helper's nested strict/cache layout and displays those rows as unqualified; the separate bindings in `analysis.json` pass. Those adapter-coverage flags are not runtime failures.

The original 019 input manifest remains intact. `inputs-manifest.operations001.json` changes the reset/stop ownership checks, input collector and an added separate profile fixture. Serving configuration, model and benchmark-source entries do not change. The supplemental snapshot follows the operational relative-path fix; it is not represented as an engine optimization.

019 has no held-out inference results and no real agentic suite in this archive. Short reasoning C2 and 32K C2 were not rerun; absence is not failure. The known 016 agentic general-task failures remain in their original evidence and are not superseded by these different general speed fixtures. Final acceptance still needs the frozen held-out plan on the exact chosen configuration. This GPU run does not prove reliability or performance on the eventual 72 GB card.

## Artifacts and reproduction

`matrix-report/` is the unchanged reviewed reporter output for flat stages and preserved missing/nested rows. `compare-cold/` and `compare-warm/` are unchanged pinned comparator outputs. `analysis.json` adds exact output identities, independently rebound raw strict/cache evidence, common-overlap analysis, request-wall operating-state summaries and the recomputed capacity audit. No reasoning text is reproduced in this summary. Correctness uses saved frozen-harness outcomes; no generated code or oracle was rerun here.

```powershell
.venv/Scripts/python.exe -B ripple-inference/research/019-chunk2048-analysis-v001/analyze_019.py --a ripple-inference/results/candidate-vllm-draft-fp8-matrix-016 --b ../pod-a-prefill/ripple-inference/results/candidate-vllm-fp8-chunk2048-019 --cache-helper ../../benchmark/cache-control-v002/run_cold_stage.py
```

The script reuses the existing 018 analysis helpers and pinned reporter/strict/overlap/capacity modules. It checks the original deployed cache-helper bytes. All source/result hashes are recorded; no inference endpoint, GPU, source archive or root branch was modified.
