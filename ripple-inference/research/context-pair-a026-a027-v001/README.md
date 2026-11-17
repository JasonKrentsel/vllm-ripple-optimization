# Same-Pod-A standard and balanced-prefill profiles

A026 uses 15 draft candidates and a 1024-token batching budget. A027 retains the same target, FP8 target KV, FP8 draft weights, BF16 draft KV and graph sizes, but uses a 2048-token budget plus `--long-prefill-token-threshold 1024`. Both complete archives are stopped cleanly. All 37 actual request payloads across the two frozen conditions match byte-for-byte.

The standard profile is the selected balanced default for reasoning/code; the combined profile remains a scoped option for concurrent long-context general work. This is a tradeoff, not a universal rejection or promotion. Original qualification is 10/16 versus 12/16 per run, with 7 paired groups qualifying. Selected headroom is 8/9 for each run, with 7 paired groups qualifying. The separate isinstance correction changes no A result. Failed/capped groups remain visible, and headroom does not replace the original 4096-cap evidence.

Sampled whole-GPU peaks are 68,613,373,952 and 68,837,769,216 bytes, below 70,000,000,000. Memory is a hard constraint, not a performance score. The exact reviewed readers bind source/model/tokenizer/prepared inputs, reset and cache counters, recorded process continuity, strict raw streaming accounting, natural quality and C2 overlap. No cross-pod ratio or eventual 72GB performance claim is made.

## Original 4096 output cap

| Group | Output TPS, 026 → 027 | Completion counts, 026 → 027 | Qualified paired change |
|---|---:|---|---:|
| general-4k-c1 | 225.61→217.06 | [2035]→[2259] | -3.79% |
| general-4k-c2 | 390.48→372.13 | [1619, 1495]→[1897, 2328] | -4.70% |
| coding-4k-c1 | 155.71→162.99 | [4096]→[3735] | unqualified |
| coding-4k-c2 | 265.25→254.24 | [3291, 2381]→[4096, 3265] | unqualified |
| general-32k-c1 | 199.66→211.97 | [3130]→[2562] | +6.17% |
| general-32k-c2 | 287.05→411.51 | [2924, 3116]→[3051, 2620] | +43.36% |
| coding-32k-c1 | 169.07→151.13 | [2789]→[2513] | -10.61% |
| coding-32k-c2 | 205.71→243.77 | [2952, 2675]→[2818, 3890] | +18.50% |
| general-64k-c1 | 196.48→196.62 | [4096]→[3215] | unqualified |
| general-64k-c2 | 183.54→394.52 | [2457, 4096]→[2749, 2880] | unqualified |
| coding-64k-c1 | 142.67→126.16 | [4096]→[2720] | unqualified |
| coding-64k-c2 | 132.47→239.25 | [2683, 3099]→[4096, 4096] | unqualified |
| general-114k-c1 | 165.57→166.13 | [3963]→[2907] | +0.34% |
| general-114k-c2 | 130.97→224.85 | [4033, 4096]→[3150, 4096] | unqualified |
| coding-114k-c1 | 128.79→148.04 | [3789]→[3224] | unqualified |
| coding-114k-c2 | 89.68→184.97 | [2571, 2734]→[4096, 2792] | unqualified |

## Separate selected 16384 headroom

| Group | Output TPS, 026 → 027 | Completion counts, 026 → 027 | Qualified paired change |
|---|---:|---|---:|
| coding-4k-c1 | 160.65→162.67 | [4691]→[3735] | +1.26% |
| coding-4k-c2 | 265.40→244.37 | [3291, 2381]→[6586, 4069] | unqualified |
| general-64k-c2 | 192.15→360.77 | [3105, 3347]→[3326, 4713] | +87.75% |
| coding-64k-c2 | 147.39→186.53 | [2916, 3214]→[6072, 2504] | unqualified |
| general-114k-c2 | 106.22→253.14 | [3155, 3015]→[3563, 4631] | +138.31% |
| coding-32k-c1 | 169.05→151.11 | [2789]→[2513] | -10.61% |
| general-64k-c1 | 201.70→196.69 | [6221]→[3215] | -2.48% |
| coding-64k-c1 | 146.70→126.15 | [4674]→[2720] | -14.01% |
| general-114k-c1 | 165.51→165.89 | [3963]→[2907] | +0.23% |

TPS in unqualified rows is diagnostic only. A027 original coding 4K C2, coding 64K C2, general 114K C2 and coding 114K C2 contain capped answers. Its headroom coding 4K C2 lane 0 naturally completes but fails 89/96 cases with TypeError from treating string inputs as mappings; the new builtin does not repair it. A026 retains its separate natural coding failures.

## Scheduling and natural-length effects

The strongest qualified gains are long-context general C2 under the selected headroom: 192.15→360.77 tokens/s at 64K (+87.8%) and 106.22→253.14 at 114K (+138.3%). These gains are largely associated with removing overlap between early decode and the other request's prefill, rather than evidence of a similar increase in kernel throughput.

| General C2 headroom | Standard026 | Combined027 |
|---|---|---|
|64K completion counts |3105 /3347 |3326 /4713 |
|64K both-output span /union |15.31s /33.50s (45.7%) |17.55s /22.23s (78.9%) |
|64K first 512 reasoning TPS, lanes |25.76 /124.66 |130.60 /144.74 |
|64K shared-interval output TPS, lanes |171.84 /219.39 |189.35 /208.03 |
|114K completion counts |3155 /3015 |3563 /4631 |
|114K both-output span /union |14.43s /57.94s (24.9%) |23.04s /32.31s (71.3%) |
|114K first 512 reasoning TPS, lanes |15.09 /77.14 |89.42 /88.02 |
|114K shared-interval output TPS, lanes |173.91 /129.40 |154.66 /140.49 |
|114K TTFT, lanes |35.89s /73.72s |64.95s /63.62s |

The 114K shared-interval lane rates do not show a 2.38× decoder increase; the total active union becomes much more balanced. Earlier TTFT becomes later while the later lane starts sooner. Natural output lengths differ as well. Shared-interval rates use actual cumulative-token endpoints strictly inside the common interval, with no interpolation; they are descriptive finite-pair evidence.

At 32K general C2, aggregate output rises 287.05→411.51 tokens/s while shared-output fraction rises 61.3%→91.2%. Shared-interval lane rates are 204.69/229.21→213.97/208.29. Several C1 results go the other way: coding 32K falls about 10.6%, coding 64K headroom falls 14.0%, and short general falls 3.8–4.7%.

## Natural long utility reasoning

Both matched utility requests use 436 prompt tokens and a 16384 cap; both finish naturally and pass their saved executable checks and strict raw-stream reconciliation. Reasoning and final-code bytes differ.

| Utility metric | A026 | A027 |
|---|---:|---:|
|Completion tokens |13346 |6815 |
|Reasoning interior tokens |12956 |6419 |
|Reasoning interior duration |98.3215s |52.9714s |
|Reasoning interior TPS |131.7718 |121.1786 |
|First512 actual tokens /duration |514 /4.67569s |512 /4.62227s |
|First512 reasoning TPS |109.9302 |110.7680 |
|Full output post-first-burst TPS |134.0865 |125.8954 |

A027 finishes a much shorter trajectory sooner, but that is not higher decode TPS. Its first 512 reasoning window is similar, while its whole reasoning-block rate is lower. Utility phase evidence remains separate from the distributed-context gate; the checkpoint extraction is preserved and matches the later full-archive observations.

Whole-request verification rounds are 2399→1319, accepted drafts 10946→5496, and proposed/verified drafts 35985→19785. Mean acceptance length with the nominal bonus is 5.5627→5.1668; accepted/proposed fraction is 30.42%→27.78%. These are request-wide counters, not reasoning-phase acceptance.

## Preserved older long-reasoning condition

The separate older schedule-at-end 128K cold pair completed on A026 with 3841/4639 tokens and both saved quality flags passing. A027's two preserved attempts each yielded 3320/16384 tokens, with the second lane capped and no warm stage. Those caps are inconclusive, not demonstrated wrong answers, and no capped speed is ranked. This older condition is distinct from the distributed-record general tasks above; both observations are retained.

The standard 15-candidate/1024-budget configuration is therefore the balanced default pending its final exact deployment and heldout validation. Retain the 2048-budget/fair-prefill profile for the measured concurrent long-general scenario, with its TTFT and quality limitations explicit. No further tuning variant is implied.

The alternative is a separately frozen launch profile; the server-wide batching/prefill settings are not automatic per-request routing. All six utility request/response/stream hashes match between the earlier checkpoint extraction and final-archive extraction.

Independent review cleared exact summary source `eb3d845c...`: only the Pod/run/module labels differ from the reviewed B helper. It replayed all 62 natural outputs under both evaluators, verified 228 raw hashes and 52 semantic group gates, recomputed all 25 A pair gates and confirmed all 37 request-byte matches. The utility strict phase recomputation matches both checkpoint and final reports exactly.
