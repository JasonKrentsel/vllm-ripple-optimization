# Saved matrix output-speed report

Raw rates remain visible for failures; comparison ratios appear only after every gate passes. Memory is a constraint, not a score.

Run: `pod-b-fp8-width7-control-001`

| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |
|---|---|---|---|---:|---:|---:|---|
| general-short-c1 / 003 / 8192 | qualified | pass | 176.04 | 176.04 | — | 67.76 | — |
| general-short-c2 / 003 / 8192 | qualified | pass/pass | 173.46/168.86 | 306.00 | 28.21 | 67.76 | — |
| reasoning-short-c1 / 003 / 16384 | qualified | pass | 96.23 | 96.23 | — | 67.76 | — |
| coding-short-c1 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| coding-short-c2 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| reasoning-short-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-32k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-128k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |

Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):

| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |
|---|---:|---:|---:|---:|---:|---|
| general-short-c1 / 003 | 0 | 3736 | 21.62 | 172.80 | 145.52 | True |
| general-short-c2 / 003 | 0 | 4211 | 24.67 | 170.70 | 145.39 | True |
| general-short-c2 / 003 | 1 | 5338 | 32.16 | 165.97 | 144.30 | True |
| reasoning-short-c1 / 003 | 0 | 5886 | 61.17 | 96.23 | 99.29 | True |

Whole-request speculative counters and cache evidence:

| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |
|---|---:|---|---|---|---|
| general-short-c1 / 003 | 0 | 3805 / 4389 / 627 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 0 | 4203 / 4886 / 698 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 1 | 5150 / 6181 / 883 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c1 / 003 | 0 | 4408 / 10745 / 1535 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |

Run: `pod-b-fp8-width15-candidate-002-partial-short`

| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |
|---|---|---|---|---:|---:|---:|---|
| general-short-c1 / 003 / 8192 | qualified | pass | 268.18 | 268.18 | — | 67.76 | — |
| general-short-c2 / 003 / 8192 | qualified | pass/pass | 274.98/255.65 | 465.66 | 15.53 | 67.76 | — |
| reasoning-short-c1 / 003 / 16384 | qualified | pass | 103.00 | 103.00 | — | 67.76 | — |
| coding-short-c1 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| coding-short-c2 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| reasoning-short-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-32k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-128k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |

Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):

| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |
|---|---:|---:|---:|---:|---:|---|
| general-short-c1 / 003 | 0 | 4546 | 17.67 | 257.25 | 170.67 | True |
| general-short-c2 / 003 | 0 | 5032 | 18.95 | 265.55 | 183.54 | True |
| general-short-c2 / 003 | 1 | 3270 | 13.62 | 240.08 | 191.07 | True |
| reasoning-short-c1 / 003 | 0 | 5167 | 50.16 | 103.00 | 120.80 | True |

Whole-request speculative counters and cache evidence:

| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |
|---|---:|---|---|---|---|
| general-short-c1 / 003 | 0 | 4772 / 7140 / 476 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 0 | 5235 / 7485 / 499 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 1 | 3607 / 5565 / 371 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c1 / 003 | 0 | 3998 / 18420 / 1228 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |

| Paired stage / cap / repeat | Qualified | Aggregate B/A | Lane B/A |
|---|---|---:|---|
| general-short-c1 / 8192 / . | True | 1.52 | 1.52 |
| general-short-c2 / 8192 / . | True | 1.52 | 1.59/1.51 |
| reasoning-short-c1 / 16384 / . | True | 1.07 | 1.07 |
| coding-short-c1 / 8192 / . | False | — | — |
| coding-short-c2 / 8192 / . | False | — | — |
| reasoning-short-c2 / 16384 / . | False | — | — |
| reasoning-32k-c2 / 16384 / . | False | — | — |
| reasoning-128k-c2 / 16384 / . | False | — | — |

General/code use post-first-burst output TPS, including reasoning/final/tool output; reasoning uses the conservative reasoning interior. Aggregate is summed phase-token deltas divided by the union of active phase intervals. Acceptance is whole-request only. Sparse cache/process evidence does not independently exclude outside traffic. Exact gate errors, natural lengths, hashes and all labeled counters are retained in JSON. No configuration is automatically promoted.
