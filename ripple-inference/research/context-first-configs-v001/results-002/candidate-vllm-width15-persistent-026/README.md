# candidate-vllm-width15-persistent-026 single-run evidence

Final stopped archive, single-run validation only. No cross-pod ranking and no replacement of original cap results.

Final guard: `server_exited`, exit `0`, peak `68613373952` bytes. Memory is a constraint, not a speed score.

## original

Eligible groups: 10/16. All failed/capped groups remain below. Raw rates in an ineligible row are diagnostic only.

| Group | Gate | Prompt / output tokens by lane | Output TPS by lane | Reasoning-only TPS by lane | Aggregate output TPS | TTFT s by lane |
|---|---|---|---|---|---:|---|
| meaningful-general-4k-c1 | qualified | 4087/2035 | 225.61 | 213.78 | 225.61 | 0.88 |
| meaningful-general-4k-c2 | qualified | 4087/1619; 4087/1495 | 220.48 / 214.27 | 201.38 / 201.57 | 390.48 | 15.58 / 14.95 |
| meaningful-coding-4k-c1 | complete_not_qualified | 4077/4096 | 155.71 | 155.04 | 155.71 | 0.87 |
| meaningful-coding-4k-c2 | qualified | 4077/3291; 4076/2381 | 153.98 / 134.40 | 144.92 / 117.16 | 265.25 | 1.16 / 1.80 |
| meaningful-general-32k-c1 | qualified | 32767/3130 | 199.66 | 189.84 | 199.66 | 7.05 |
| meaningful-general-32k-c2 | qualified | 32767/2924; 32767/3116 | 213.71 / 153.78 | 204.81 / 147.21 | 287.05 | 14.69 / 7.35 |
| meaningful-coding-32k-c1 | qualified | 32757/2789 | 169.07 | 156.65 | 169.07 | 7.08 |
| meaningful-coding-32k-c2 | qualified | 32757/2952; 32756/2675 | 147.06 / 109.05 | 136.36 / 98.89 | 205.71 | 26.74 / 19.49 |
| meaningful-general-64k-c1 | complete_not_qualified | 65527/4096 | 196.48 | 196.62 | 196.48 | 16.53 |
| meaningful-general-64k-c2 | complete_not_qualified | 65527/2457; 65527/4096 | 184.36 / 114.79 | 175.15 / 115.22 | 183.54 | 34.30 / 16.88 |
| meaningful-coding-64k-c1 | complete_not_qualified | 65516/4096 | 142.67 | 142.97 | 142.67 | 16.58 |
| meaningful-coding-64k-c2 | qualified | 65516/2683; 65516/3099 | 78.18 / 118.38 | 70.51 / 108.88 | 132.47 | 16.85 / 34.27 |
| meaningful-general-114k-c1 | qualified | 114687/3963 | 165.57 | 159.82 | 165.57 | 35.63 |
| meaningful-general-114k-c2 | complete_not_qualified | 114687/4033; 114687/4096 | 166.70 / 71.79 | 160.74 / 71.99 | 130.97 | 73.71 / 35.90 |
| meaningful-coding-114k-c1 | complete_not_qualified | 114668/3789 | 128.79 | 122.47 | 128.79 | 35.58 |
| meaningful-coding-114k-c2 | qualified | 114668/2571; 114668/2734 | 48.04 / 128.69 | 42.56 / 118.01 | 89.68 | 35.84 / 73.63 |

Failures are classified by the saved frozen semantic checker; this report does not execute generated code again.
- meaningful-coding-4k-c1 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-general-64k-c1 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-general-64k-c2 lane1: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-coding-64k-c1 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-general-114k-c2 lane1: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-coding-114k-c1 lane0: `executed_program_or_answer_failed`, finish `stop`, output `3789`; saved executable failures `89/96`. Original quality flag remains `fail`.

## headroom

Eligible groups: 8/9. All failed/capped groups remain below. Raw rates in an ineligible row are diagnostic only.

| Group | Gate | Prompt / output tokens by lane | Output TPS by lane | Reasoning-only TPS by lane | Aggregate output TPS | TTFT s by lane |
|---|---|---|---|---|---:|---|
| meaningful-coding-4k-c1 | qualified | 4077/4691 | 160.65 | 153.20 | 160.65 | 0.87 |
| meaningful-coding-4k-c2 | qualified | 4077/3291; 4076/2381 | 154.07 / 134.40 | 145.00 / 117.15 | 265.40 | 1.11 / 1.73 |
| meaningful-general-64k-c2 | qualified | 65527/3105; 65527/3347 | 92.45 / 218.20 | 86.37 / 213.04 | 192.15 | 16.88 / 34.31 |
| meaningful-coding-64k-c2 | complete_not_qualified | 65516/2916; 65516/3214 | 120.73 / 83.11 | 112.27 / 76.39 | 147.39 | 34.27 / 16.87 |
| meaningful-general-114k-c2 | qualified | 114687/3155; 114687/3015 | 60.22 / 149.56 | 55.54 / 141.46 | 106.22 | 35.89 / 73.72 |
| meaningful-coding-32k-c1 | qualified | 32757/2789 | 169.05 | 156.63 | 169.05 | 7.08 |
| meaningful-general-64k-c1 | qualified | 65527/6221 | 201.70 | 197.89 | 201.70 | 16.60 |
| meaningful-coding-64k-c1 | qualified | 65516/4674 | 146.70 | 140.62 | 146.70 | 16.64 |
| meaningful-general-114k-c1 | qualified | 114687/3963 | 165.51 | 159.81 | 165.51 | 35.61 |

Failures are classified by the saved frozen semantic checker; this report does not execute generated code again.
- meaningful-coding-64k-c2 lane0: `executed_program_or_answer_failed`, finish `stop`, output `2916`; saved executable failures `86/96`. Original quality flag remains `fail`.

## Separate utility diagnostic

Saved quality pass `True`, strict raw-stream binding `True`, completion `13346`, observed output TPS `134.09`. This is the older utility workload with its own 16,384 cap, not a distributed-context group or a cross-pod comparison.

Per-request whole-stream draft counts, acceptance denominators, first512 windows, exact request/output hashes, C2 span overlap and common-overlap rates remain in JSON. Request-wide acceptance is not reasoning-phase acceptance. All output TPS uses frozen cumulative-count generation intervals; response/task wall time is not substituted.

Single trials can differ in natural output length and content. These inventories establish evidence for each run separately. Same-pod counterparts must be compared later with exact matching conditions; no cross-pod ratio or universal winner is inferred.
