# Prefill threshold 1024: faster observed cold output, slower warm pair

020 adds `--long-prefill-token-threshold 1024` to 019's 2,048-token batch budget; environments and other command arguments match. Relative to 016, both the 1,024→2,048 budget change and the threshold addition differ. All corresponding request files match byte for byte. Short C1 reasoning/final outputs also match both controls; every long reasoning trajectory differs.

| Condition | 016 primary TPS | 019 primary TPS | 020 primary TPS | 020 vs 019 | 020 vs 016 |
|---|---:|---:|---:|---:|---:|
| Short reasoning C1 | 96.652 | 97.191 | 96.930 | −0.27% | +0.29% |
| Cold long reasoning C2 aggregate | 84.202 | 90.803 | 119.467 | +31.57% | +41.88% |
| Warm long reasoning C2 aggregate | 143.950 | 153.420 | 132.541 | −13.61% | −7.93% |

Output TPS is the primary objective. These are cumulative-token rates inside the conservative reasoning block; C2 uses summed measured token deltas divided by the union of active intervals. Neither total request-time ratios nor legacy burst estimates substitute for them. All six observed comparisons pass matched-input, saved quality, strict usage, memory and cache gates. This mixed result does not establish a universal default improvement.

## First-output alignment changes the cold measurement

| Cold measurement | 016 | 019 | 020 |
|---|---:|---:|---:|
| TTFT lane 0 / lane 1, seconds | 73.047 / 35.766 | 65.050 / 32.521 | 64.298 / 63.946 |
| First-output gap, seconds | 37.281 | 32.530 | 0.352 |
| First-512 reasoning TPS lane 0 / lane 1 | 73.82 / 13.44 | 76.83 / 13.95 | 74.10 / 80.14 |
| Full reasoning TPS lane 0 / lane 1 | 89.99 / 41.80 | 90.46 / 43.48 | 72.69 / 82.84 |
| Completion tokens lane 0 / lane 1 | 6563 / 2761 | 9758 / 3017 | 2243 / 4996 |

Lane 1 emits first in all three runs. In 020, the requests begin visible generation almost together, rather than one stream spending roughly 33–37 seconds generating while its peer has not yet emitted. This is consistent with reduced other-request prefill interference inside the early output-rate interval. It is not an independent GPU trace proving the duration of each prefill kernel. Earliest TTFT nearly doubles versus 019, while the later request's TTFT changes little; retain this latency tradeoff even though output TPS is the ranking objective.

The first-512 gain for lane 1 is large, but its generated tokens differ. The same-lane rate during common observed reasoning does not show a comparable gain:

| Condition / run | Both reasoning spans / union, seconds | Both fraction | Trailing one-span seconds | Lane TPS strictly inside common overlap |
|---|---:|---:|---:|---|
| Cold 016 | 27.639 / 109.439 | 25.3% | 44.683 | 72.87 / 82.47 |
| Cold 019 | 35.904 / 139.466 | 25.7% | 71.350 | 77.32 / 75.91 |
| Cold 020 | 30.031 / 59.606 | 50.4% | 29.534 | 72.86 / 75.09 |
| Warm 016 | 61.161 / 82.341 | 74.3% | 21.150 | 81.99 / 79.95 |
| Warm 019 | 37.520 / 41.435 | 90.6% | 3.886 | 78.59 / 79.29 |
| Warm 020 | 22.780 / 33.197 | 68.6% | 10.370 | 79.18 / 75.64 |

These inner windows use actual cumulative observations strictly within both spans, with no interpolation. They describe finite requests and possible scheduling stalls, not steady-state or isolated kernel throughput. Cold output lengths change substantially, so alignment, trajectory and tail effects all contribute to the observed aggregate result. A claim that decode kernels became 31.6% faster is unsupported.

Warm outputs change from 019's 3442/3027 to 020's 1862/2651 tokens. Full lane rates decline from 81.73/79.18 to 79.19/78.20 TPS, and less overlap plus a longer one-stream tail lower aggregate TPS. Warm first-512 rates are 69.95/77.05 versus 019's 73.98/78.22. Warm TTFT remains around 0.53–0.62 seconds. Short C1 retains exactly 5,226 completion tokens and 5,171 measured interior tokens; its sub-1% changes have no repeatability estimate.

## Feasibility and outstanding gates

The independent offline capacity audit reproduces **128,992/128,991 prompt tokens plus 2,048 output tokens each, 21.308203 seconds overlap, 80 running-at-least-two samples inside it, and zero measured preemptions**. Four saved feature probes pass. Final guarded whole-GPU peak is **68,890,198,016 bytes**, below 70,000,000,000, with normal exit. This remains sampled memory evidence and does not establish performance on the future 72 GB card.

Cold and warm strict reports bind to the current raw artifacts. Reset confirmation, consecutive counter coverage/monotonicity, process continuity and exact cold→warm request identity pass. Aggregate cache hits do not prove complete individual lane retention; per-lane cached counts remain unavailable. Whole-request speculative counters are retained but never attributed to the reasoning phase or used to claim speculation-on/off acceleration.

No held-out or full agentic suite has run on 020. The cold-stage gain is promising for its observed workload, while warm regression and missing broader final tests prevent a universal promotion claim. Preserve 016/019 controls and evaluate any combined changes separately. Quality here uses saved frozen-harness validators plus independent accounting/cache/capacity checks; no model, generated tool or oracle was executed by this analysis.

`analysis.json` contains all nine unique run-stage records, six comparisons, raw identity hashes, first-512/common-overlap details, cache evidence, request-wall operating-state summaries and the reproduced capacity audit. The six `compare-*` directories preserve the unchanged pinned comparator reports and window CSVs. No private reasoning text is printed in this summary.

```powershell
.venv/Scripts/python.exe -B ripple-inference/research/020-prefillfair-analysis-v001/analyze_020.py --ref016 ripple-inference/results/candidate-vllm-draft-fp8-matrix-016 --ref019 ../pod-a-prefill/ripple-inference/results/candidate-vllm-fp8-chunk2048-019 --candidate ../pod-a-prefill/ripple-inference/results/candidate-vllm-fp8-prefillfair-020 --cache-helper ../../benchmark/cache-control-v002/run_cold_stage.py
```

All analysis reuses the existing pinned 018/019, matrix, strict, overlap, replay and capacity helpers. Root-owned archives are read-only. No inference, server lifecycle, benchmark-source or main-branch action occurred.
