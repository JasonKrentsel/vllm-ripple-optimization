# First offline isinstance replay

Source-reviewed reader7135 and worker7b45; original artifacts and live evaluator remain unchanged. Compatibility independently replayed all32 natural responses under both oracles: all64 output objects match,114 raw file hashes match, all26 supplemental group gates recompute, and the76-slot inventory is complete.

All76 slots are present:32 natural completions were evaluated under both old and new workers,6 capped slots remain inconclusive, and38 slots from non-final A027/B006 are pending. All32 original checker outcomes were reproduced. No cross-pod ranking or paired speedup is calculated.

| Run | Condition | Coding groups | Original qualified | Supplemental qualified |
|---|---|---:|---:|---:|
| a026 | original | 8 | 5 | 5 |
| a026 | headroom | 5 | 4 | 4 |
| b005 | original | 8 | 2 | 3 |
| b005 | headroom | 5 | 2 | 3 |

The only recovered cases are B005 original coding114K C1 and B005 headroom coding64K C2 lane0. Both pass all96 cases and strict integer checks under the new worker; their original safe-call rejection is retained. Both groups also retain the reviewed raw accounting, source, cache/PID, memory and overlap gates.

| Natural original failure | Lane | New result | Executed failing cases |
|---|---:|---|---:|
| a026/original/meaningful-coding-114k-c1 | 0 | fail; executed program | 89/96 |
| a026/headroom/meaningful-coding-64k-c2 | 0 | fail; executed program | 86/96 |
| b005/original/meaningful-coding-64k-c1 | 0 | fail; executed program | 86/96 |
| b005/original/meaningful-coding-114k-c1 | 0 | pass; builtin coverage corrected | 0/96 |
| b005/headroom/meaningful-coding-4k-c1 | 0 | fail; executed program | 96/96 |
| b005/headroom/meaningful-coding-64k-c2 | 0 | pass; builtin coverage corrected | 0/96 |
| b005/headroom/meaningful-coding-64k-c1 | 0 | fail; executed program | 86/96 |

The five remaining natural failures raise TypeError on string indexing instead of implementing the supplied contract. Their failed cases are not excused by the builtin addition. Caps remain inconclusive, including any capped lane in a C2 group. The original and headroom conditions are separate; the headroom cohort does not replace the original4096-token results.

On this initial two-config inventory, the corresponding complete16-group original totals would be unchanged10/16 for A026 and supplemented9/16 for B005; the9-group headroom totals would be unchanged8/9 and supplemented6/9. Those totals combine the unchanged general results in context-first-configs-v001 with this coding-only supplement. They are not a performance ranking.
