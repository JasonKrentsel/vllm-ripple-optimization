# Combined prefill candidate: retain the qualification limits

Candidate004 retained width15 and capture32 from002, changed the maximum batched-token budget1024→2048, and added `--long-prefill-token-threshold 1024`. Other serving arguments and environment were checked equal before launch. Four features and strict independent C2 capacity passed; capacity had20.698 seconds of decode overlap,77 correlated two-running samples and zero measured preemptions. The final continuous sampled whole-device peak was **68,831,477,760 bytes**. The server stopped cleanly after all planned checks.

| Qualified short group | Width15 plain002 | Combined004 |
|---|---:|---:|
| General C1, output tokens/s |268.180|271.388|
| General C2, aggregate output tokens/s |465.662|515.373|
| Scheduling C1, reasoning tokens/s |103.005|109.394|

These are single-trial deployment observations with natural outputs, not isolated kernel effects. Output lengths and overlap must be audited before attributing aggregate changes to scheduling. Coding C1 passed; the original coding C2 gate remains false because lane1 used `while` syntax rejected by the frozen evaluator. A separately versioned evaluator audit applies identical rules to every candidate without changing original results.

The first cold128K pair **failed qualification**: lane0 completed correctly, while lane1 exhausted16,384 output tokens without a final answer. The reviewed wrapper refused warm replay. Its raw234.044 aggregate reasoning rate is unqualified and must not be ranked or pooled.

Exactly one unchanged repeat was authorized, with the launch argv differing only in output directory. It passed both cold and exact-prompt replay, at146.275 and168.522 aggregate reasoning tokens/s respectively, with positive aggregate device-prefix hits. Per-lane cached-token evidence remains unavailable. `long-stability-plan.json` binds the original failed summary; `long-stability-outcome.json` presents both trials. This is **one failed cold pair and one passing cold/replay pair**, not held-out validation or proof of reliable long completion. The passing repeat does not replace the first result.

Real agentic tuning scored10/12 at both C1 and C2, with only `general_field_projection` and `general_time_order` failing. Whole suites remain unqualified for ranking. Category eligibility and same-category C2 overlap require the independent reader; success of orchestration alone is not a speed qualification.

Keep plain width15 as the stronger default pending broader review. Combined004 is a scoped candidate with promising short results and mixed long stability, not a universal winner. No more B variants are planned. Pod B remains provisioned, with its GPU server stopped; root owns account-level shutdown and final deployment decisions.

Complete613-file evidence is under `../results/pod-b-fp8-width15-prefillfair-004/`. Transport SHA256`b566f1e0578449828359d927f75880109ea55d0ca74d476e1e4fa38d1c8fc76d` and every member hash/size were verified locally. The actual API credential was absent from every archived file. Model weights and dependencies remain outside Git.
