# Pod B context candidate006: complete, pending independent paired report

The width15 candidate retains the native draft attention backend, BF16 draftKV, online FP8 draft weights, targetNVFP4/FP8KV,1024 batched-token budget and all serving parameters from B002. Against B005, the intended changes are speculative width7→15 and graph capture coverage adding32. These are complete deployment comparisons, not isolated width causality. Rates below use the original frozen oracle plus strict-stream eligibility; separate uniform evaluator/source/cache/paired audits remain authoritative supplements.

Startup took38.220 seconds. Four feature smokes and strict independent C2 capacity passed with128992/128991 prompt tokens plus2048 output reservations,64 correlated two-running samples during decode overlap and zero observed preemptions. Final sampled whole-device peak was **68,615,471,104 bytes**. The owned server stopped after every planned workload; the pod remains provisioned and billable until root releases it.

Original4096-budget matrix:10 eligible groups and6 capped groups, with no completed functional failures. The fixed nine-group16384 headroom cohort produced7 eligible groups and2 completed functional failures, with no caps. Coding64KC1/C2 remain failed under the original checker; preserve them alongside the passing original-budget coding64KC2 run. Candidate-only32KC2 caps were not silently added to the preselected headroom cohort.

The separate old utility coding C1 diagnostic completed correctly with6180 output tokens at132.334 outputTPS, versus B0055704 tokens at118.342TPS. Natural output length differed. Both original checkers and strict-stream gates passed; reasoning-only throughput and any category-wide comparison require the independent reader.

## Original4096 budget

| Group | Outcome by lane | Output tokens | Eligible output TPS |
|---|---|---|---:|
| coding-114k-c1 | pass | 2352 | 129.539 |
| coding-114k-c2 | pass, pass | 2839, 2446 | 88.980 |
| coding-32k-c1 | inconclusive | 4096 | — |
| coding-32k-c2 | inconclusive, pass | 4096, 3942 | — |
| coding-4k-c1 | inconclusive | 4096 | — |
| coding-4k-c2 | pass, pass | 3283, 2381 | 269.270 |
| coding-64k-c1 | inconclusive | 4096 | — |
| coding-64k-c2 | pass, pass | 4095, 3413 | 156.724 |
| general-114k-c1 | pass | 3690 | 215.688 |
| general-114k-c2 | pass, inconclusive | 4033, 4096 | — |
| general-32k-c1 | pass | 2873 | 247.654 |
| general-32k-c2 | inconclusive, pass | 4096, 2457 | — |
| general-4k-c1 | pass | 1560 | 220.703 |
| general-4k-c2 | pass, pass | 1619, 1495 | 396.809 |
| general-64k-c1 | pass | 3761 | 200.566 |
| general-64k-c2 | pass, pass | 2457, 2728 | 165.775 |

## Separate16384 headroom

| Group | Outcome by lane | Output tokens | Eligible output TPS |
|---|---|---|---:|
| coding-32k-c1 | pass | 5686 | 155.591 |
| coding-4k-c1 | pass | 5311 | 157.199 |
| coding-4k-c2 | pass, pass | 3283, 2381 | 269.221 |
| coding-64k-c1 | fail | 9543 | — |
| coding-64k-c2 | fail, pass | 2670, 3214 | — |
| general-114k-c1 | pass | 3690 | 215.979 |
| general-114k-c2 | pass, pass | 4037, 4437 | 135.905 |
| general-64k-c1 | pass | 3761 | 200.622 |
| general-64k-c2 | pass, pass | 2457, 2728 | 165.809 |

## Reproducibility and limits

Full762-file evidence is under `../results/pod-b-context-width15-candidate-006/`; inventory `context006-archive.json`. Transport SHA256 is `1300387415bed24e83638b89a3c8dec0c0c9d8ae71e1ffd72c67807c266d9667`. Every member hash/size was verified and the actual API credential was absent. The earlier ready-state checkpoint under `../results/checkpoint006-original-matrix/` remains unchanged.

Serving snapshot source is7e534de6b7a7f303f9a6d01da1984c64adc30e6f. Component manifests distinguish the original controllerc01b3c7307decd87bcdf10e661c98db2ed572158, context release87b99f07ed590162268b251a46615b4eb95e6c60, diagnostic controllersb9c6c7fbc4af5deed9ea93af597a55c05132adef and builder852e4ece47d7c5b6f0754cd43e0fcaeae1594c67. Exact original and supplemental TARs preserve deployed bytes. Earlier commits do not purport to contain later source components.

Final generated caches from all B experiments were saved locally outsideGit: `work/pod-b-final-generated-caches.tar.gz`, SHA256`75f1d31544e8fe14a9c2dcb25acb07387a58fd109c62f4179af8f1d6ba08a785`. All2325 files/593,994,995 uncompressed bytes verified. `final-cache-manifest.json` records each hash; `final-autotune.tar` preserves33 small autotune files. These are accumulated driver/path-dependent caches after the final server stopped, not per-run cache snapshots or portable executable guarantees.

No cross-pod raw ranking, no pooling of caps/errors into successful throughput, and no inference of reasoning-phase acceptance from whole-request counters. C2 values are aggregate output rates. This tuning matrix is not held-out validation. A sampled guard is not a hard allocation limit, and the eventual72GB GPU remains untested. Parent owns final deployment selection, held-out validation and account-level pod release.
