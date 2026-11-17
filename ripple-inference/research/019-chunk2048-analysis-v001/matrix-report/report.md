# Saved matrix output-speed report

Raw rates remain visible for failures; comparison ratios appear only after every gate passes. Memory is a constraint, not a score.

Run: `candidate-vllm-draft-fp8-matrix-016`

| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |
|---|---|---|---|---:|---:|---:|---|
| coding-short-c1 / 003 / 8192 | qualified | pass | 114.88 | 114.88 | — | 68.23 | — |
| coding-short-c2 / 003 / 8192 | qualified | pass/pass | 119.17/115.32 | 202.58 | 44.29 | 67.77 | — |
| general-short-c1 / 003 / 8192 | qualified | pass | 171.60 | 171.60 | — | 67.64 | — |
| general-short-c2 / 003 / 8192 | qualified | pass/pass | 172.29/167.90 | 334.17 | 28.85 | 67.77 | — |
| reasoning-128k-c2 / 003 / 16384 | qualified | pass/pass | 90.06/41.84 | 84.28 | 27.63 | 67.94 | — |
| reasoning-32k-c2 / 003 / 16384 | qualified | pass/pass | 95.78/81.07 | 143.89 | 33.09 | 67.94 | — |
| reasoning-short-c1 / 003 / 16384 | qualified | pass | 96.65 | 96.65 | — | 67.32 | — |
| reasoning-short-c2 / 003 / 16384 | qualified | pass/pass | 97.22/93.87 | 157.36 | 38.57 | 67.64 | — |
| reasoning-128k-c2 / 003 / 16384 | unqualified | pass/pass | 89.99/41.80 | 84.20 | 27.64 | 67.94 | strict_stream |
| reasoning-128k-c2 / 003 / 16384 | unqualified | pass/pass | 84.58/79.94 | 143.95 | 61.16 | 67.94 | cache, strict_stream |

Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):

| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |
|---|---:|---:|---:|---:|---:|---|
| coding-short-c1 / 003 | 0 | 5816 | 51.85 | 112.16 | 97.89 | True |
| coding-short-c2 / 003 | 0 | 4897 | 42.25 | 115.89 | 105.86 | True |
| coding-short-c2 / 003 | 1 | 6619 | 58.62 | 112.91 | 100.12 | True |
| general-short-c1 / 003 | 0 | 4554 | 27.02 | 168.53 | 134.70 | True |
| general-short-c2 / 003 | 0 | 4289 | 25.30 | 169.52 | 150.47 | True |
| general-short-c2 / 003 | 1 | 4336 | 26.36 | 164.51 | 134.31 | True |
| reasoning-128k-c2 / 003 | 0 | 6508 | 72.26 | 90.06 | 73.88 | True |
| reasoning-128k-c2 / 003 | 1 | 2707 | 64.70 | 41.84 | 13.45 | True |
| reasoning-32k-c2 / 003 | 0 | 4460 | 46.57 | 95.78 | 101.66 | True |
| reasoning-32k-c2 / 003 | 1 | 3252 | 40.11 | 81.07 | 45.88 | True |
| reasoning-short-c1 / 003 | 0 | 5171 | 53.50 | 96.65 | 103.05 | True |
| reasoning-short-c2 / 003 | 0 | 5854 | 60.21 | 97.22 | 93.53 | True |
| reasoning-short-c2 / 003 | 1 | 3621 | 38.57 | 93.87 | 109.99 | True |
| reasoning-128k-c2 / 003 | 0 | 6508 | 72.32 | 89.99 | 73.82 | True |
| reasoning-128k-c2 / 003 | 1 | 2707 | 64.76 | 41.80 | 13.44 | True |
| reasoning-128k-c2 / 003 | 0 | 6964 | 82.34 | 84.58 | 79.35 | True |
| reasoning-128k-c2 / 003 | 1 | 4889 | 61.16 | 79.94 | 79.70 | True |

Whole-request speculative counters and cache evidence:

| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |
|---|---:|---|---|---|---|
| coding-short-c1 / 003 | 0 | 4839 / 9380 / 1340 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| coding-short-c2 / 003 | 0 | 4189 / 7679 / 1097 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| coding-short-c2 / 003 | 1 | 5485 / 10486 / 1498 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c1 / 003 | 0 | 4486 / 5334 / 762 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 0 | 4265 / 4998 / 714 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 1 | 4288 / 5180 / 740 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 0 | 5014 / 10843 / 1549 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 1 | 2076 / 4788 / 684 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-32k-c2 / 003 | 0 | 3416 / 7707 / 1101 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-32k-c2 / 003 | 1 | 2500 / 5684 / 812 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c1 / 003 | 0 | 3885 / 9387 / 1341 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c2 / 003 | 0 | 4410 / 10507 / 1501 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c2 / 003 | 1 | 2713 / 6755 / 965 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 0 | 5014 / 10843 / 1549 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 1 | 2076 / 4788 / 684 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 0 | 5310 / 11998 / 1714 | server proposals | unavailable | unavailable |
| reasoning-128k-c2 / 003 | 1 | 3695 / 8764 / 1252 | server proposals | unavailable | unavailable |

Run: `candidate-vllm-fp8-chunk2048-019`

| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |
|---|---|---|---|---:|---:|---:|---|
| coding-short-c1 / 003 / 8192 | qualified | pass | 115.32 | 115.32 | — | 68.81 | — |
| coding-short-c2 / 003 / 8192 | qualified | pass/pass | 119.29/111.30 | 204.02 | 44.24 | 68.22 | — |
| general-short-c1 / 003 / 8192 | qualified | pass | 171.47 | 171.47 | — | 68.22 | — |
| general-short-c2 / 003 / 8192 | qualified | pass/pass | 174.89/168.69 | 304.90 | 27.71 | 68.22 | — |
| reasoning-short-c1 / 003 / 16384 | qualified | pass | 97.19 | 97.19 | — | 68.22 | — |
| reasoning-128k-c2 / 003 / 16384 | unqualified | pass/pass | 90.46/43.48 | 90.80 | 35.90 | 68.22 | strict_stream |
| reasoning-128k-c2 / 003 / 16384 | unqualified | pass/pass | 81.73/79.18 | 153.42 | 37.52 | 68.22 | cache, strict_stream |
| reasoning-short-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-32k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-128k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |

Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):

| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |
|---|---:|---:|---:|---:|---:|---|
| coding-short-c1 / 003 | 0 | 5816 | 51.65 | 112.60 | 97.43 | True |
| coding-short-c2 / 003 | 0 | 4897 | 42.21 | 116.01 | 106.04 | True |
| coding-short-c2 / 003 | 1 | 5985 | 55.06 | 108.70 | 100.29 | True |
| general-short-c1 / 003 | 0 | 4554 | 27.05 | 168.32 | 134.05 | True |
| general-short-c2 / 003 | 0 | 5602 | 32.44 | 172.67 | 154.43 | True |
| general-short-c2 / 003 | 1 | 3989 | 24.17 | 165.06 | 140.12 | True |
| reasoning-short-c1 / 003 | 0 | 5171 | 53.20 | 97.19 | 103.84 | True |
| reasoning-128k-c2 / 003 | 0 | 9702 | 107.25 | 90.46 | 76.83 | True |
| reasoning-128k-c2 / 003 | 1 | 2962 | 68.12 | 43.48 | 13.95 | True |
| reasoning-128k-c2 / 003 | 0 | 3384 | 41.41 | 81.73 | 73.98 | True |
| reasoning-128k-c2 / 003 | 1 | 2973 | 37.55 | 79.18 | 78.22 | True |

Whole-request speculative counters and cache evidence:

| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |
|---|---:|---|---|---|---|
| coding-short-c1 / 003 | 0 | 4842 / 9359 / 1337 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| coding-short-c2 / 003 | 0 | 4188 / 7686 / 1098 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| coding-short-c2 / 003 | 1 | 4931 / 9891 / 1413 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c1 / 003 | 0 | 4486 / 5334 / 762 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 0 | 5404 / 6244 / 892 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| general-short-c2 / 003 | 1 | 3995 / 4809 / 687 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-short-c1 / 003 | 0 | 3886 / 9380 / 1340 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 0 | 7449 / 16163 / 2309 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 1 | 2218 / 5593 / 799 | server proposals | complete | external_prefix_cache_hits_total=0.00; prefix_cache_hits_total=0.00 |
| reasoning-128k-c2 / 003 | 0 | 2581 / 6020 / 860 | server proposals | unavailable | unavailable |
| reasoning-128k-c2 / 003 | 1 | 2250 / 5439 / 777 | server proposals | unavailable | unavailable |

| Paired stage / cap / repeat | Qualified | Aggregate B/A | Lane B/A |
|---|---|---:|---|
| coding-short-c1 / 8192 / . | True | 1.00 | 1.00 |
| coding-short-c2 / 8192 / . | True | 1.01 | 1.00/0.97 |
| general-short-c1 / 8192 / . | True | 1.00 | 1.00 |
| general-short-c2 / 8192 / . | True | 0.91 | 1.02/1.00 |
| reasoning-128k-c2 / 16384 / . | False | — | — |
| reasoning-32k-c2 / 16384 / . | False | — | — |
| reasoning-short-c1 / 16384 / . | True | 1.01 | 1.01 |
| reasoning-short-c2 / 16384 / . | False | — | — |
| reasoning-128k-c2 / 16384 / replay128k-c2-001\cold | False | — | — |
| reasoning-128k-c2 / 16384 / replay128k-c2-001\warm | False | — | — |

General/code use post-first-burst output TPS, including reasoning/final/tool output; reasoning uses the conservative reasoning interior. Aggregate is summed phase-token deltas divided by the union of active phase intervals. Acceptance is whole-request only. Sparse cache/process evidence does not independently exclude outside traffic. Exact gate errors, natural lengths, hashes and all labeled counters are retained in JSON. No configuration is automatically promoted.
