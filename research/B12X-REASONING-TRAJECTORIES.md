# B12x output identity and reasoning-speed drivers

Runs 010 and 011 generated **byte-identical reasoning and final text on both tasks**, with identical reported usage and initial request payloads. Their speculative counters and acceptance histograms are **not identical**. This is a stronger same-output comparison than 005 versus the B12x runs, but it is not an identical-speculation-work trace.

## Correct scheduling task

| Run | Total output tokens | Reasoning-interior tokens | Reasoning TPS | Whole-request rounds | Mean accepted length incl. bonus | Whole-response seconds | Effective wall ms/round |
|---|---:|---:|---:|---:|---:|---:|---:|
| 005: Baseline draft7 | 5,226 | 5,171 | 93.2414 | 1,317 | 3.96811 | 55.9573 | 42.4884 |
| 009: Draft15 | 5,522 | 5,463 | 93.2831 | 1,354 | 4.07755 | 58.9901 | 43.5673 |
| 010: FlashInfer B12x | 8,448 | 8,390 | 90.1013 | 2,163 | 3.90569 | 93.6288 | 43.2865 |
| 011: Native B12x | 8,448 | 8,390 | 84.5300 | 2,170 | 3.89309 | 99.7880 | 45.9853 |

For identical scheduling output, FlashInfer B12x 010 measured 6.59% higher reasoning TPS than native B12x 011. The native run took 6.58% longer overall. Its round count increased only 0.324%, while effective wall time per round increased 6.235%. Thus most of the observed time gap is associated with the effective cost per verification round, rather than the small difference in accepted drafts. These whole-request accounting ratios include prefill and transport; they are not isolated GPU forward-pass or kernel timings.

Widening the draft from 7 to 15 (005→009) increases whole-request mean accepted length from 3.96811 to 4.07755, while effective rounds/s falls from 23.5358 to 22.9530. The natural scheduling output also changes from 5,226 to 5,522 tokens. Reasoning TPS remains essentially level at 93.2414 versus 93.2831 in these single trials. More accepted tokens per round alone does not establish an output-speed gain; draft/verification cost and output trajectory also matter.

The whole-request identity is `completion tokens / wall seconds = (completion tokens / verification rounds) × (verification rounds / wall seconds)`. Server mean accepted length includes a nominal bonus and can differ slightly from emitted completion tokens per round at termination. It must not be substituted for a reasoning-phase acceptance statistic.

## Exact identity and counter checks

| Task | 010 rounds / accepted / proposed=verified | 011 rounds / accepted / proposed=verified | Text/usage equal? | Quality |
|---|---:|---:|---|---|
| Assignment | 3,213 / 13,176 / 22,491 | 3,225 / 13,164 / 22,575 | Yes | Both capped/inconclusive |
| Scheduling | 2,163 / 6,285 / 15,141 | 2,170 / 6,278 / 15,190 | Yes | Both pass |

The assignment runs both cap at 16,384 completion tokens. Their 117.3507 versus 109.8483 reasoning TPS are diagnostic only and do not qualify as successful assignment performance. All four configurations' assignment attempts remain inconclusive.

Combined exact-text SHA256 values shared by 010/011:

- Assignment: `f11936fb7ed5f77b4c10cc071bc56ddea1765d2d3e353fa9e1547a40a2d8cc57`.
- Scheduling: `b91eb00c208e503c3b19d5941e5a213c4daba9665ae00fb55f828d416e986cb1`.

Combined hashes cover compact sorted JSON with unmodified reasoning and final strings, including null state. Individual UTF-8 field hashes, full histograms and exact counters are in the companion JSON; no reasoning text is reproduced. Both 005 and 009 differ from this B12x output trajectory. Identical visible text and token counts do not establish identical hidden token IDs or per-round acceptance ordering.

## GPU state during measured requests only

| Task / run | State samples | Power median W | Temperature min/median/max C | SM clock min/median/max MHz | Memory clock MHz | Power limit W |
|---|---:|---:|---:|---:|---:|---:|
| Assignment / 010 | 139 | 354.307 | 34/53/55 | 2310/2422/2422 | 12481 | 600 |
| Scheduling / 010 | 93 | 356.010 | 55/55/56 | 2422/2422/2422 | 12481 | 600 |
| Assignment / 011 | 149 | 350.877 | 39/53/55 | 2302/2422/2422 | 12481 | 600 |
| Scheduling / 011 | 99 | 352.548 | 55/55/55 | 2422/2422/2422 | 12481 | 600 |

These summaries use only guard samples inside each request's recorded wall interval, excluding startup and idle gaps. Operating state is sampled approximately once per second; it can miss short transients. During scheduling both runs report a steady 2,422 MHz SM clock, 12,481 MHz memory clock and 600 W power limit. Temperature and power are context, not a causal explanation for the speed difference. There is no evidence here of a sustained sampled-clock difference, and these sparse sensors cannot rule out every operating-state effect.

The request-window sampled NVML peaks were 67,330,572,288 bytes for 010 and 67,351,543,808 for 011, both below 70,000,000,000. Memory remains a constraint and does not rank one run above another.

The frozen 010/011 comparator passes workload/model/hash identity checks and qualifies the scheduling pair; the failed assignment pair remains visible. One trial per configuration cannot establish statistical confidence or an engine-wide/kernel-wide winner. These results do not justify promoting either B12x configuration over the current measured baseline solely from this scheduling case; baseline comparisons also retain the natural-output trajectory caveat.

Artifacts: `COMPARISON-B12X010-011/` contains the unchanged frozen-comparator output. `B12X-REASONING-TRAJECTORIES.json` contains all eight request records, exact hashes/counters, operating-state ranges, source hashes and configuration metadata. Every raw stream was rechecked with the strict final-usage/timestamp validator. No GPU or root-repository changes were made.
