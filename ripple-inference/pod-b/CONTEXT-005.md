# Pod B context control005: complete, awaiting same-pod candidate comparison

This is the width7 control with native draft attention, BF16 draftKV and online FP8 draft weights. Target checkpoint, FP8 targetKV,1024 batched-token budget and all serving parameters remain identical to B001. No width15 speed claim follows from this control alone. Rates below are provisional frozen-harness plus strict-stream eligibility; independent cache/source/paired review remains required.

All four feature smokes and strict two-request capacity passed: each prompt reserves2048 output tokens within131072;54 correlated two-running samples and about14.416 seconds of decode overlap, with zero measured preemptions. Final sampled whole-device peak was **68,682,579,968 bytes**. The owned server stopped cleanly before B006 started; the pod remains provisioned and billable.

Original4096-budget matrix:8 eligible groups,6 capped groups and2 completed functional-error groups. Separate headroom:5 eligible groups,3 functional-error groups and1 capped group. The headroom union was frozen from original A026/B005 controls before candidate comparison. Only outer output caps changed4096→16384; exact prompts, source, tokenizer and oracle stayed fixed. B005 coding64KC1 was selected because A026 capped; its original B005 functional error remains distinct. General114KC1 still exhausted16384; there is no further cap escalation.

The separately declared old utility coding C1 diagnostic completed naturally and correctly with5704 output tokens at118.342 outputTPS. Its original checker and strict stream gate passed. This is a separate workload from the context-coding matrix.

## Original4096 budget

| Group | Outcome by lane | Output tokens | Eligible output TPS |
|---|---|---|---:|
| coding-114k-c1 | fail | 4060 | — |
| coding-114k-c2 | pass, pass | 3476, 2910 | 91.264 |
| coding-32k-c1 | inconclusive | 4096 | — |
| coding-32k-c2 | pass, pass | 3069, 2060 | 161.894 |
| coding-4k-c1 | inconclusive | 4096 | — |
| coding-4k-c2 | inconclusive, pass | 4096, 2895 | — |
| coding-64k-c1 | fail | 3530 | — |
| coding-64k-c2 | inconclusive, pass | 4096, 2926 | — |
| general-114k-c1 | inconclusive | 4096 | — |
| general-114k-c2 | pass, inconclusive | 4027, 4096 | — |
| general-32k-c1 | pass | 2714 | 138.229 |
| general-32k-c2 | pass, pass | 1954, 3643 | 181.223 |
| general-4k-c1 | pass | 1899 | 157.822 |
| general-4k-c2 | pass, pass | 2050, 1820 | 261.885 |
| general-64k-c1 | pass | 2858 | 138.048 |
| general-64k-c2 | pass, pass | 4093, 1728 | 132.378 |

## Separate16384 headroom

| Group | Outcome by lane | Output tokens | Eligible output TPS |
|---|---|---|---:|
| coding-32k-c1 | pass | 4777 | 130.431 |
| coding-4k-c1 | fail | 6518 | — |
| coding-4k-c2 | pass, pass | 9395, 2895 | 172.981 |
| coding-64k-c1 | fail | 3530 | — |
| coding-64k-c2 | fail, pass | 5789, 2926 | — |
| general-114k-c1 | inconclusive | 16384 | — |
| general-114k-c2 | pass, pass | 4027, 5364 | 115.907 |
| general-64k-c1 | pass | 2858 | 138.046 |
| general-64k-c2 | pass, pass | 4201, 2798 | 149.380 |

## Reproducibility and limits

Full764-file evidence is under `../results/pod-b-context-width7-control-005/`; inventory `context005-archive.json`. Transport SHA256 is `a7007706f774fd4f2350dd79495baf98a81e865c9de4d9771776363248106d96`. Every member hash/size was verified locally and the actual API credential was absent. The earlier ready-state checkpoint under `../results/checkpoint005-original-matrix/` remains unchanged.

Serving snapshot source is9db24173e9cb9fb20af3fd4751b53022c6227134; original matrix controllerc01b3c7307decd87bcdf10e661c98db2ed572158; context release87b99f07ed590162268b251a46615b4eb95e6c60; diagnostic controllersb9c6c7fbc4af5deed9ea93af597a55c05132adef; headroom builder852e4ece47d7c5b6f0754cd43e0fcaeae1594c67. These are distinct components, not a claim that the earlier serving commit contains the later benchmark package. Exact deployed TARs and component manifests bind runtime bytes independently of checkout line endings.

This is a tuning dataset, not held-out validation. Preserve all caps and errors; do not pool them into successful throughput. Natural output trajectories can differ across concurrency and configurations. C2 rates are aggregate, not per-user speed. Whole-request speculation counters cannot establish reasoning-phase acceptance. The sampled70GB guard is not a hardware allocation limit, and the destination72GB GPU remains untested.
