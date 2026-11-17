# pod-b-context-width7-control-005 single-run evidence

Final stopped archive, single-run validation only. No cross-pod ranking and no replacement of original cap results.

Final guard: `server_exited`, exit `0`, peak `68682579968` bytes. Memory is a constraint, not a speed score.

## original

Eligible groups: 8/16. All failed/capped groups remain below. Raw rates in an ineligible row are diagnostic only.

| Group | Gate | Prompt / output tokens by lane | Output TPS by lane | Reasoning-only TPS by lane | Aggregate output TPS | TTFT s by lane |
|---|---|---|---|---|---:|---|
| meaningful-general-4k-c1 | qualified | 4087/1899 | 157.82 | 152.96 | 157.82 | 0.87 |
| meaningful-general-4k-c2 | qualified | 4087/2050; 4087/1820 | 138.76 / 146.14 | 133.87 / 139.69 | 261.89 | 1.12 / 1.75 |
| meaningful-coding-4k-c1 | complete_not_qualified | 4077/4096 | 129.03 | 129.13 | 129.03 | 0.82 |
| meaningful-coding-4k-c2 | complete_not_qualified | 4077/4096; 4076/2895 | 116.27 / 122.11 | 116.34 / 116.70 | 195.38 | 1.64 / 1.11 |
| meaningful-general-32k-c1 | qualified | 32767/2714 | 138.23 | 133.70 | 138.23 | 7.16 |
| meaningful-general-32k-c2 | qualified | 32767/1954; 32767/3643 | 100.21 / 154.20 | 93.44 / 151.27 | 181.22 | 7.41 / 14.64 |
| meaningful-coding-32k-c1 | complete_not_qualified | 32757/4096 | 125.80 | 125.95 | 125.80 | 7.15 |
| meaningful-coding-32k-c2 | qualified | 32757/3069; 32756/2060 | 125.75 / 84.00 | 120.44 / 75.89 | 161.89 | 14.74 / 7.49 |
| meaningful-general-64k-c1 | qualified | 65527/2858 | 138.05 | 134.80 | 138.05 | 16.65 |
| meaningful-general-64k-c2 | qualified | 65527/4093; 65527/1728 | 93.17 / 140.74 | 90.12 / 136.22 | 132.38 | 16.97 / 34.23 |
| meaningful-coding-64k-c1 | complete_not_qualified | 65516/3530 | 118.11 | 114.89 | 118.11 | 16.64 |
| meaningful-coding-64k-c2 | complete_not_qualified | 65516/4096; 65516/2926 | 105.00 / 72.99 | 105.13 / 67.69 | 124.64 | 34.16 / 16.88 |
| meaningful-general-114k-c1 | complete_not_qualified | 114687/4096 | 129.43 | 129.62 | 129.43 | 35.66 |
| meaningful-general-114k-c2 | complete_not_qualified | 114687/4027; 114687/4096 | 65.73 / 116.87 | 63.05 / 116.86 | 111.88 | 36.01 / 73.50 |
| meaningful-coding-114k-c1 | complete_not_qualified | 114668/4060 | 105.72 | 101.57 | 105.72 | 35.63 |
| meaningful-coding-114k-c2 | qualified | 114668/3476; 114668/2910 | 107.30 / 48.08 | 102.93 / 43.80 | 91.26 | 73.42 / 35.94 |

Failures are classified by the saved frozen semantic checker; this report does not execute generated code again.
- meaningful-coding-4k-c1 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-coding-4k-c2 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-coding-32k-c1 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-coding-64k-c1 lane0: `executed_program_or_answer_failed`, finish `stop`, output `3530`; saved executable failures `86/96`. Original quality flag remains `fail`.
- meaningful-coding-64k-c2 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-general-114k-c1 lane0: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-general-114k-c2 lane1: `truncation_inconclusive`, finish `length`, output `4096`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.
- meaningful-coding-114k-c1 lane0: `isinstance_evaluator_coverage_unresolved`, finish `stop`, output `4060`; saved executable failures `0/0`. Original quality flag remains `fail`.

An `isinstance` rejection is an unresolved evaluator-coverage case: the prompt permits safe builtins without listing the restricted worker set. It is not a demonstrated wrong answer, and no pass is granted here. A separately versioned equal revalidation would be needed.

## headroom

Eligible groups: 5/9. All failed/capped groups remain below. Raw rates in an ineligible row are diagnostic only.

| Group | Gate | Prompt / output tokens by lane | Output TPS by lane | Reasoning-only TPS by lane | Aggregate output TPS | TTFT s by lane |
|---|---|---|---|---|---:|---|
| meaningful-coding-4k-c1 | complete_not_qualified | 4077/6518 | 136.96 | 135.08 | 136.96 | 0.85 |
| meaningful-coding-4k-c2 | qualified | 4077/9395; 4076/2895 | 133.30 / 122.12 | 131.57 / 116.71 | 172.98 | 1.66 / 1.13 |
| meaningful-general-64k-c2 | qualified | 65527/4201; 65527/2798 | 141.99 / 80.31 | 139.39 / 75.94 | 149.38 | 34.11 / 16.88 |
| meaningful-coding-64k-c2 | complete_not_qualified | 65516/5789; 65516/2926 | 114.40 / 73.06 | 111.39 / 67.74 | 128.34 | 34.10 / 16.85 |
| meaningful-general-114k-c2 | qualified | 114687/4027; 114687/5364 | 65.88 / 122.89 | 63.21 / 121.02 | 115.91 | 36.01 / 73.32 |
| meaningful-coding-32k-c1 | qualified | 32757/4777 | 130.43 | 127.32 | 130.43 | 7.12 |
| meaningful-general-64k-c1 | qualified | 65527/2858 | 138.05 | 134.78 | 138.05 | 16.66 |
| meaningful-coding-64k-c1 | complete_not_qualified | 65516/3530 | 118.09 | 114.87 | 118.09 | 16.58 |
| meaningful-general-114k-c1 | complete_not_qualified | 114687/16384 | 142.02 | 142.04 | 142.02 | 35.68 |

Failures are classified by the saved frozen semantic checker; this report does not execute generated code again.
- meaningful-coding-4k-c1 lane0: `executed_program_or_answer_failed`, finish `stop`, output `6518`; saved executable failures `96/96`. Original quality flag remains `fail`.
- meaningful-coding-64k-c2 lane0: `isinstance_evaluator_coverage_unresolved`, finish `stop`, output `5789`; saved executable failures `0/0`. Original quality flag remains `fail`.
- meaningful-coding-64k-c1 lane0: `executed_program_or_answer_failed`, finish `stop`, output `3530`; saved executable failures `86/96`. Original quality flag remains `fail`.
- meaningful-general-114k-c1 lane0: `truncation_inconclusive`, finish `length`, output `16384`; saved executable failures `0/0`. Original quality flag remains `inconclusive`.

An `isinstance` rejection is an unresolved evaluator-coverage case: the prompt permits safe builtins without listing the restricted worker set. It is not a demonstrated wrong answer, and no pass is granted here. A separately versioned equal revalidation would be needed.

## Separate utility diagnostic

Saved quality pass `True`, strict raw-stream binding `True`, completion `5704`, observed output TPS `118.34`. This is the older utility workload with its own 16,384 cap, not a distributed-context group or a cross-pod comparison.

Per-request whole-stream draft counts, acceptance denominators, first512 windows, exact request/output hashes, C2 span overlap and common-overlap rates remain in JSON. Request-wide acceptance is not reasoning-phase acceptance. All output TPS uses frozen cumulative-count generation intervals; response/task wall time is not substituted.

Single trials can differ in natural output length and content. These inventories establish evidence for each run separately. Same-pod counterparts must be compared later with exact matching conditions; no cross-pod ratio or universal winner is inferred.
