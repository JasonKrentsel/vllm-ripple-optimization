# Saved matrix output-speed report

Raw rates remain visible for failures; comparison ratios appear only after every gate passes. Memory is a constraint, not a score.

Run: `baseline-vllm-matrix-015`

| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |
|---|---|---|---|---:|---:|---:|---|
| coding-short-c1 / 002 / 8192 | qualified | pass | 109.82 | 109.82 | — | 67.97 | — |
| coding-short-c2 / 002 / 8192 | qualified | pass/pass | 112.81/112.89 | 219.55 | 52.72 | 67.97 | — |
| general-short-c1 / 002 / 4096 | unqualified | inconclusive | 159.15 | 159.15 | — | 67.97 | quality, cache, strict_stream, original_speed, request_eligibility |
| reasoning-128k-c2 / 002 / 16384 | qualified | pass/pass | 76.20/55.00 | 102.63 | 65.61 | 68.14 | — |
| reasoning-32k-c2 / 002 / 16384 | qualified | pass/pass | 91.78/81.49 | 148.72 | 51.66 | 68.14 | — |
| reasoning-short-c2 / 002 / 16384 | qualified | pass/pass | 90.17/88.22 | 153.25 | 41.06 | 67.97 | — |
| general-short-c1 / 003 / 8192 | qualified | pass | 162.22 | 162.22 | — | 68.14 | — |
| general-short-c2 / 003 / 8192 | qualified | pass/pass | 165.20/157.04 | 287.80 | 29.76 | 68.14 | — |
| reasoning-short-c1 / 003 / 16384 | qualified | pass | 93.15 | 93.15 | — | 68.14 | — |

Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):

| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |
|---|---:|---:|---:|---:|---:|---|
| coding-short-c1 / 002 | 0 | 5816 | 54.22 | 107.26 | 93.90 | True |
| coding-short-c2 / 002 | 0 | 5599 | 50.77 | 110.28 | 107.16 | True |
| coding-short-c2 / 002 | 1 | 5921 | 53.66 | 110.34 | 86.34 | True |
| general-short-c1 / 002 | 0 | 4080 | 25.59 | 159.44 | 130.50 | True |
| reasoning-128k-c2 / 002 | 0 | 5287 | 69.38 | 76.20 | 73.43 | True |
| reasoning-128k-c2 / 002 | 1 | 5658 | 102.87 | 55.00 | 13.52 | True |
| reasoning-32k-c2 / 002 | 0 | 4741 | 51.66 | 91.78 | 95.46 | True |
| reasoning-32k-c2 / 002 | 1 | 5746 | 70.51 | 81.49 | 44.59 | True |
| reasoning-short-c2 / 002 | 0 | 5177 | 57.42 | 90.17 | 83.41 | True |
| reasoning-short-c2 / 002 | 1 | 3622 | 41.06 | 88.22 | 104.89 | True |
| general-short-c1 / 003 | 0 | 4555 | 28.63 | 159.12 | 130.33 | True |
| general-short-c2 / 003 | 0 | 5611 | 34.41 | 163.06 | 144.05 | True |
| general-short-c2 / 003 | 1 | 3989 | 26.00 | 153.40 | 130.95 | True |
| reasoning-short-c1 / 003 | 0 | 5171 | 55.51 | 93.15 | 99.17 | True |

Whole-request speculative counters and cache evidence:

| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |
|---|---:|---|---|---|---|
| coding-short-c1 / 002 | 0 | 4857 / 9254 / 1322 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| coding-short-c2 / 002 | 0 | 4729 / 8617 / 1231 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| coding-short-c2 / 002 | 1 | 4998 / 9100 / 1300 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c1 / 002 | 0 | 3497 / 4228 / 604 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 002 | 0 | 3984 / 9492 / 1356 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 002 | 1 | 4322 / 9737 / 1391 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-32k-c2 / 002 | 0 | 3656 / 8022 / 1146 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-32k-c2 / 002 | 1 | 4351 / 10115 / 1445 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c2 / 002 | 0 | 3881 / 9464 / 1352 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c2 / 002 | 1 | 2710 / 6776 / 968 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c1 / 003 | 0 | 4488 / 5320 / 760 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 0 | 5417 / 6223 / 889 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 1 | 3989 / 4851 / 693 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c1 / 003 | 0 | 3911 / 9205 / 1315 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |

Run: `candidate-vllm-draft-fp8-matrix-016`

| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |
|---|---|---|---|---:|---:|---:|---|
| coding-short-c1 / 003 / 8192 | qualified | pass | 114.88 | 114.88 | — | 68.23 | — |
| general-short-c1 / 003 / 8192 | qualified | pass | 171.60 | 171.60 | — | 67.64 | — |
| reasoning-short-c1 / 003 / 16384 | qualified | pass | 96.65 | 96.65 | — | 67.32 | — |
| general-short-c2 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| coding-short-c2 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| reasoning-short-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-32k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-128k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |

Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):

| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |
|---|---:|---:|---:|---:|---:|---|
| coding-short-c1 / 003 | 0 | 5816 | 51.85 | 112.16 | 97.89 | True |
| general-short-c1 / 003 | 0 | 4554 | 27.02 | 168.53 | 134.70 | True |
| reasoning-short-c1 / 003 | 0 | 5171 | 53.50 | 96.65 | 103.05 | True |

Whole-request speculative counters and cache evidence:

| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |
|---|---:|---|---|---|---|
| coding-short-c1 / 003 | 0 | 4839 / 9380 / 1340 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c1 / 003 | 0 | 4486 / 5334 / 762 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c1 / 003 | 0 | 3885 / 9387 / 1341 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |

| Paired stage / cap / repeat | Qualified | Aggregate B/A | Lane B/A |
|---|---|---:|---|
| coding-short-c1 / 8192 / . | True | 1.05 | 1.05 |
| coding-short-c2 / 8192 / . | False | — | — |
| general-short-c1 / 4096 / . | False | — | — |
| reasoning-128k-c2 / 16384 / . | False | — | — |
| reasoning-32k-c2 / 16384 / . | False | — | — |
| reasoning-short-c2 / 16384 / . | False | — | — |
| general-short-c1 / 8192 / . | True | 1.06 | 1.06 |
| general-short-c2 / 8192 / . | False | — | — |
| reasoning-short-c1 / 16384 / . | True | 1.04 | 1.04 |

General/code use post-first-burst output TPS, including reasoning/final/tool output; reasoning uses the conservative reasoning interior. Aggregate is summed phase-token deltas divided by the union of active phase intervals. Acceptance is whole-request only. Sparse cache/process evidence does not independently exclude outside traffic. Exact gate errors, natural lengths, hashes and all labeled counters are retained in JSON. No configuration is automatically promoted.
