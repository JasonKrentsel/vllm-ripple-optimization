# Parser and agentic results — candidate 013

**The parser passed all three feature gates. Agentic coding and reasoning categories passed at both concurrency levels; general tasks passed 2/4, so neither complete 12-task suite qualifies for an overall speed ranking.** Final guard peak was **68,690,903,040 bytes**, below 70,000,000,000; the server exited normally. These are sampled whole-device measurements, not an allocation hard cap.

The run used baseline005 serving parameters: Red Hat mixed NVFP4 target, FP8 target KV, BF16 DFlash draft KV, draft width 7, 131,072-token maximum context, two sequences, chunk 1024 and memory fraction .655. The changes were the optional `ripple_prefill_experimental` reasoning parser, its plugin path, and explicit XGrammar. The plugin SHA-256 was `de648a550ca17f099b2cd23845c5b37a70ddade11b0babfaa9eabbfc8d165ec7`.

## Feature gates

The ordinary regression smoke passed plain streaming, nested schema output, a schema conflicting with the prompt, and an actual tool execution/follow-up. The explicit-prefill arithmetic test also returned the correct structured answer, 6668, with streamed reasoning and verified speculative decoding.

| Explicit-prefill case | Prompt tokens | Reasoning tokens | Completion tokens | Accepted / proposed drafts | Acceptance | Verification rounds |
|---|---:|---:|---:|---:|---:|---:|
| Quick arithmetic, schema | 40 | 71 | 81 | 67 / 98 | 68.37% | 14 |
| Natural six-job schedule, unconstrained | 261 | **4,837** | 4,874 | 3,579 / 9,058 | 39.51% | 1,294 |
| Natural six-job schedule, schema | 261 | **5,113** | 5,150 | 3,839 / 9,177 | 41.83% | 1,311 |
| Long checksum, unconstrained | **122,749** | 92 | 113 | 93 / 133 | 69.92% | 19 |
| Long checksum, schema | **122,749** | 92 | 113 | 94 / 126 | 74.60% | 18 |

Every row ended normally (`stop`) and passed its independent answer validator. The two schedule answers were feasible optimal schedules with makespan 12; the validator permits different valid witnesses. Both exceeded the natural-reasoning gate's 512-token threshold without padding or forced minimum length. Server-reported reasoning lengths equal separately retokenized lengths for these responses; separately tokenized fields are not generally additive to total usage.

The long-context requests reserved 8,192 output tokens within the 131,072 window and passed retrieved-value/checksum validation. Their 92-token rationales establish **reasoning plus structured output at long context**, not sustained long-reasoning performance. They ran sequentially at concurrency one; this test does not re-prove two simultaneous near-128K requests.

Acceptance uses accepted draft tokens divided by proposed draft tokens, with proposed equal to verified in every table row. These are **whole-request** counters. They cannot locate acceptance specifically within reasoning or final JSON, and positive acceptance alone does not prove speedup. The sequential unconstrained/schema probes deliberately change grammar and can reuse prefixes; their legacy burst-normalized TPS values are not used for ranking. The feature-run configuration also permits archive-transfer activity, which further limits timing comparisons.

Evidence: [quick](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/results/candidate-vllm-reasoning-json-013/parser-quick/summary.json), [natural](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/results/candidate-vllm-reasoning-json-013/parser-natural/summary.json), [long](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/results/candidate-vllm-reasoning-json-013/parser-long/summary.json).

## Optional plugin boundary

The plugin's `adjust_request` returns through the ordinary native path when no explicit open assistant `<think>` continuation is present. That ordinary tool mode passed the regression and agentic tests. **Explicit-prefilled tools remain unsupported:** an opted-in request with tools and tool choice other than `none` raises an error. Its constrained prefill mode supports explicit JSON schema, not regex, choice, arbitrary grammar, structural tags or bare `json_object` requests. These are intentional source-level limits, not capabilities established by ordinary tool success. See [plugin source, lines 123–157](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/plugins/ripple-prefill-v003/ripple_prefill_reasoning.py:123).

## Agentic output speed

These are the `cumulative-agentic-v3-r2` harness's **category-qualified** measurements within candidate 013. C1 is single-stream aggregate delivery rate; C2 is aggregate throughput across overlapping output intervals, not the speed of each individual stream. **Treat these as provisional observational rates.** The primary timing audit found no bulk transfer during C1, but C2 overlapped SCP of the C1 result archive (session 20893; small result data). That overlap limits timing isolation without invalidating functional passes or the harness's accounting gates. Clean matched runs 015/016 are intended to supply ranking evidence.

| Category / measured phase | C1 passes | C1 output tok/s | C2 passes | C2 aggregate output tok/s |
|---|---:|---:|---:|---:|
| Coding, after first output burst | 4/4 | **116.24** | 4/4 | **167.46** |
| Reasoning, interior reasoning intervals | 4/4 | **113.72** | 4/4 | **215.62** |
| General | 2/4 | Unqualified | 2/4 | Unqualified |

Coding measurements covered all 16 C1 turns and 18 C2 turns, with 12 and 14 actual tool executions respectively. They include assistant output through the coding/tool loop, rather than code-text tokens alone. Coding had 2 turns with complete 512-token observation windows at C1 and 3 at C2; reasoning had 3 at each concurrency. All required primary-phase intervals had coverage. At C2, coding output intervals overlapped for 8.325 seconds and reasoning interiors for 22.399 seconds; telemetry also observed two running requests. No preemptions were observed in either suite.

The primary numerator is cumulative-token deltas after excluded initial/boundary bursts; the denominator is the **union of measured active intervals**, excluding tool/prefill gaps. This is not end-to-end task throughput or device-token timing. Reasoning-only coverage of the coding category is incomplete, so no separate coding-reasoning rate is qualified. The measurement/gating definitions are in [agentic_speed.py](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/bench-v3-r2/agentic_speed.py) and [strict stream validation](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/bench-v3-r2/stream_speed.py).

Whole-request draft acceptance, summed before dividing, was coding **2,330/4,081 (57.09%)** and reasoning **5,610/10,031 (55.93%)** at C1; coding **2,718/4,557 (59.64%)** and reasoning **5,824/9,527 (61.13%)** at C2. Counters were present for every turn. These category totals still do not isolate acceptance within the measured reasoning phase.

Both suites finished **10/12**. The same failed IDs remain included:

- `general_field_projection`: both runs returned `ash:Bo` followed by `birch:Ada`; the correct enabled-west projection is `ash:Bo` followed by `iris:Li`. This is a content error.
- `general_time_order`: expected exactly `A,C,B,D`. C1 supplied extra prose and the wrong final order `A, C, D, B`. C2 eventually included the correct IDs, but also explanatory prose, violating the exact-output instruction. Its strict failure is retained.

General outputs also lacked a complete 512-token observation window, independently preventing qualified speed. These failures do not by themselves establish a parser regression: the requests used the ordinary native path, and this run supplies no matched plugin-off correctness comparison. They do establish that the full suite did not pass.

Evidence: [C1 summary](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/results/candidate-vllm-reasoning-json-013/agentic-v3-tuning-c1/summary.json), [C2 summary](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/results/candidate-vllm-reasoning-json-013/agentic-v3-tuning-c2/summary.json), [final guard state](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/ripple-inference/results/candidate-vllm-reasoning-json-013/state.json). This is one repetition of a small deterministic tuning suite, not broad model-quality validation, a parser-overhead measurement, a speculation-on/off comparison or an engine winner. The [machine-readable companion](C:/Users/Jason/Documents/Codex/2026-11-16/do-you/outputs/reference/PARSER-AND-AGENTIC-013.json) retains exact counts, failed responses, gates and 22 evidence-file hashes.
