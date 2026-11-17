# Clean agentic 015 versus 016

Coding and reasoning pass all four tasks in each run. Their measured output rates improve with the FP8-draft candidate on this small fixed tuning suite. Every full suite remains **10/12**, so there is no overall-suite or general-category winner.

| Category / phase | Concurrency | 015 TPS | 016 TPS | Change | Completion tokens 015 → 016 |
|---|---:|---:|---:|---:|---:|
| coding / post_first_burst | 1 | 116.216 | 123.838 | +6.56% | 2921 → 2921 |
| reasoning / reasoning_inner | 1 | 113.723 | 119.551 | +5.12% | 7047 → 7047 |
| coding / post_first_burst | 2 | 149.234 | 165.283 | +10.75% | 3492 → 3572 |
| reasoning / reasoning_inner | 2 | 216.524 | 220.993 | +2.06% | 7094 → 8078 |

C1 is pooled sequential active generation; C2 is aggregate over the union of observed output intervals. Coding includes assistant/tool-call output after each first burst. Reasoning excludes ambiguous boundary bursts and final answers. Prefill, tool execution and idle gaps are excluded from these generation denominators and remain in saved wall metrics. Ratios are conditional on the separately recorded effective server/model/template/default equivalence; the agentic manifests themselves do not bind server manifests.

All 96 saved HTTP requests pass the offline accounting and control audit: shared initial prompts/tools/sampling; actual tool feedback; saved read/write file state; final test inputs; final cumulative usage; raw stream phase accounting; cache-reset evidence; and sampled memory. The frozen comparator reports no benchmark-input mismatch. Quality uses the saved frozen-harness validation outcomes; this reader does not rerun generated code/oracles or reconstruct response text from raw SSE. It checks the saved response/feedback chain and stream accounting independently. Neither benchmark code nor old data was changed.

At C1, all 24 corresponding requests and all 24 assistant messages are identical after removing only runtime tool-call IDs. This includes exact reasoning/content and function arguments, compared by hashes without publishing reasoning text. Raw later requests differ because those IDs differ. Completion lengths and actual tool input/results match throughout. At C2, only 18/24 normalized requests and 14/24 assistant messages match; natural trajectories and lengths differ, so these are finite-suite deployment comparisons rather than same-output kernel measurements.

Each suite contains four actual read→write→test→final-answer coding loops: 16 assistant turns, 12 tool executions, and four final external validations. Primary coding spans are measurable on all 16 turns, but only two turns supply a 512-token window. Reasoning has four measured turns and three 512-token windows. Coding's secondary reasoning-only coverage remains incomplete: 5/14 expected turns at C1 and 6/14 at C2, for both deployments; it receives no complete-category reasoning-only speed ranking.

The same two general tasks fail in every suite. `general_field_projection` includes an excluded east-region record: both 015 suites and 016 C1 also omit a required west-region record, while 016 C2 includes all three records. `general_time_order` is wrong and adds prose in both C1 runs and 016 C2; 015 C2 contains the correct sequence but violates the exact-output instruction with extra prose. These are preserved natural-stop failures, not truncations. General responses are also too short for sustained-speed coverage (no 512-token window). No oracle or output was regraded.

C2 coding output overlap grows 8.109→8.403 seconds; reasoning overlap grows 22.598→24.871 seconds. The reasoning output count also grows 7,094→8,078 tokens. The aggregate increases therefore must not be read as identical-work latency reductions or steady-state capacity results. The separate fixed-pair matrix shows mixed C2 aggregate results, including regressions; this agentic suite does not establish a universal FP8-draft winner.

| Run | C | Correct | Completion tokens | Whole-suite wall seconds | Sampled NVML peak bytes |
|---|---:|---:|---:|---:|---:|
| baseline-vllm-matrix-015 | 1 | 10/12 | 10035 | 91.229 | 68144267264 |
| baseline-vllm-matrix-015 | 2 | 10/12 | 10691 | 53.612 | 68144267264 |
| candidate-vllm-draft-fp8-matrix-016 | 1 | 10/12 | 10035 | 86.664 | 67949232128 |
| candidate-vllm-draft-fp8-matrix-016 | 2 | 10/12 | 11721 | 54.556 | 67949232128 |

Wall values include prefill/tools/idle and are supporting diagnostics, not decode TPS. No observed preemptions occur. Memory passes the 70,000,000,000-byte constraint; it is not ranked. Reset occurs once before each full suite, and later tool-history prefixes may be reused. Full cache counters and whole-request proposed/verified/accepted/round counts are retained in JSON. Those counters cannot establish reasoning-phase acceptance or speculative speedup without a matched no-speculation control.

This is one run of a small tuning set at each concurrency, with no repetition-based uncertainty estimate or held-out quality claim. Detailed evidence: `paired-agentic015-016-reviewed/report.json`; request/message identity hashes and concise metrics: `AGENTIC-015-016.json`.
