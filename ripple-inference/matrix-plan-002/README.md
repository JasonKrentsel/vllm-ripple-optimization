# Minimal output-speed matrix 002

This package adds **seven groups / twelve HTTP requests per serving configuration**, using the frozen speed harness. It selects the previously successful six-job scheduling task and does not replace, erase or rescore the capped assignment attempts. The assignment task is excluded prospectively from this new bounded matrix. No endpoint calls, GPU execution, server changes or edits to existing harnesses were made while preparing this package.

| Stage | Category / context | Concurrency | Requests | Output cap per request | Streaming timeout |
|---|---|---:|---:|---:|---:|
| general-short-c1 | General catalog / short | 1 | 1 | 4,096 | 300 s |
| coding-short-c1 | Four-function module / short | 1 | 1 | 8,192 | 420 s |
| general-short-c2 | General catalog / short | 2 | 2 | 4,096 | 420 s |
| coding-short-c2 | Four-function module / short | 2 | 2 | 8,192 | 600 s |
| reasoning-short-c2 | Six-job schedule / short | 2 | 2 | 16,384 | 600 s |
| reasoning-32k-c2 | Six-job schedule / 32K prompt | 2 | 2 | 16,384 | 900 s |
| reasoning-128k-c2 | Six-job schedule / 128K total window | 2 | 2 | 16,384 | 1,200 s |

The maximum configured generation budget is 135,168 tokens per configuration, normally much less with natural EOS. The schedule retains its existing 16,384-token cap; it previously finished in 5,226 tokens on baseline 005 and candidate 012. That observation does not guarantee completion or length at c2/long context. General/coding remain the existing deterministic useful-generation tasks: exact 96-row CSV and executable validation of four repairs. The coding speed case is a single module response, separate from actual agentic tool loops below.

For 32K, the prompt target is 32,768. For 128K, the prompt target is **114,560 = 131,072 − 16,384 − 128**, with up to 256 tokens of fitting slack. These are 131,072-token *configured total windows*, not 131,072-token input prompts. If generation naturally ends early, the actual occupied context is smaller. This long-context reasoning-speed matrix supplements the separate near-limit capacity stress and retrieval tests; it does not replace them. Background records deliberately contain no required task facts.

## Frozen preparation and exact commands

Copy this directory unchanged to `/workspace/ripple-opt/matrix-plan-002`. Keep the original deployed `speed-bench`, `bench-v2`, `bench-v3-r2`, `bench-expanded` and `reasoning-cases-v2` directories unchanged. `source-manifest.json` pins the expected source bytes and new fixture changes. The primary agent should verify these hashes before execution.

Prepare once with the installed **local tokenizer only**, before timed runs. The frozen harness's `--prepare-only` returns before constructing Client or Telemetry, so this stage does not call the endpoint or use the GPU:

```bash
bash /workspace/ripple-opt/matrix-plan-002/commands.sh prepare
```

This produces two immutable prepared files under `/workspace/ripple-opt/prepared/matrix-plan-002/`, followed by `prepared-audit.json`. The audit recounts the full chat template using the local tokenizer, validates every reserve, checks the exact seven-group set, hashes messages/token IDs, measures the c2 token-prefix overlap and records repeated prompts across groups. It makes no endpoint call. It must pass before timed work. Preparation/tokenization has **not** been run on the real pod as part of this local task.

Set the active immutable experiment directory and a truthful cache policy label. Substitute the actual run ID; `SERVER_INPUTS` defaults to that run's existing `inputs-manifest.json`:

```bash
export RUN_DIR=/workspace/ripple-opt/runs/ACTUAL_RUN_ID
export CACHE_LABEL=matrix002-cold-per-group
bash /workspace/ripple-opt/matrix-plan-002/commands.sh general-short-c1
bash /workspace/ripple-opt/matrix-plan-002/commands.sh coding-short-c1
bash /workspace/ripple-opt/matrix-plan-002/commands.sh general-short-c2
bash /workspace/ripple-opt/matrix-plan-002/commands.sh coding-short-c2
bash /workspace/ripple-opt/matrix-plan-002/commands.sh reasoning-short-c2
bash /workspace/ripple-opt/matrix-plan-002/commands.sh reasoning-32k-c2
bash /workspace/ripple-opt/matrix-plan-002/commands.sh reasoning-128k-c2
```

Execute these one at a time, inspecting results and establishing the declared cache state between commands. The script never clears caches, restarts servers, changes GPU state or launches all stages automatically. The primary agent owns those operations. `ENGINE`, `BASE_URL`, `MODEL`, `PYTHON`, `ROOT`, `PLAN`, `PREP` and `SERVER_INPUTS` can be supplied as environment variables without editing package bytes. Keep the prepared files and all measurement parameters identical on a comparison configuration. Existing output directories are refused by the frozen harness.

Seven stages per configuration means fourteen groups / twenty-four requests for two configurations. A first pass can reserve roughly 15–20 minutes for short general/code and another 20–30 minutes for the three reasoning stages; these are scheduling allowances, not measured predictions. Listed per-request timeouts sum to 74 minutes across sequential groups before setup/checking overhead; they are not a precise whole-matrix deadline because event/read timing and validation add overhead. Stop scheduling further stages when the primary agent's remaining budget cannot accommodate one. Preserve every failure, timeout and partial artifact. Do not run slower no-spec controls across the full matrix before selecting a useful bounded subset.

## Task selection, concurrency and caching caveats

- `--max-cases` selects the beginning of the prepared order; it is not a task-ID filter. `reasoning-schedule-only.json` is an exact task-object subset with provenance, so assignment cannot be accidentally selected.
- `--prepared` filters by category, context and concurrency. Its stored output cap, messages and repeats take precedence: `--max-output-tokens` and `--repeats` do not rewrite prepared requests. New caps/repeats require a newly versioned preparation on both sides.
- The seed includes task ID, context, repeat and lane, but **not concurrency**. Short c1 is exactly the same as c2 lane 0. Fresh c1 followed by c2 without a cache reset would warm that lane. Capture full prefix-cache metrics before/after every group and use the primary agent's validated reset or fresh-cache procedure for a cold label. An arbitrary label does not prove cache equivalence.
- Each c2 request starts with a different archive seed before the task body. General lanes also have different catalog data; coding/scheduling lanes share the substantive problem but have different initial user prefixes. Long lanes have independently generated random records. A tiny common template prefix is expected; the CPU audit rejects a common prefix of 256 tokens or more. These are independent HTTP contexts, not two distinct mathematical problems.
- The barrier releases both HTTP requests together; the server may still serialize prefill. Require positive observed reasoning/output phase overlap and inspect the running-request gauge and preemption counters. Configured c2 alone is not evidence of concurrent decode. If long c2 has no overlap, retain that result as unqualified and prepare a separately versioned staged-start experiment rather than silently changing this matrix.
- Temperature is fixed at zero, but the frozen speed harness does not send the metadata seed to the server. Do not claim bitwise output reproducibility across concurrent scheduling or engines. Compare output hashes and natural lengths after each run.

Rank general/coding by measured post-first-burst cumulative output TPS and reasoning by reasoning-interior TPS. For c2 use summed measured token deltas divided by the union of active phase intervals, and preserve per-lane rates. Report first-512 metrics and nonuniform windows, correctness, natural length, truncation and overlap alongside the primary rates. Keep whole-request acceptance separate from phase-only rates. Apply the strict offline final-usage/timestamp validator to the frozen speed harness's raw streams before final ranking. NVML total-minus-free below 70,000,000,000 bytes is a gate, not a score. Server/template/default parity remains external deployment evidence.

## Actual tool-loop tuning and held-out checks

For the new live bench-v3-r2 suite, use **8,192 tokens per coding turn, eight turns maximum**. This leaves room for reasoning plus real tool calls without forcing output length. In archived vLLM004, all four coding tasks completed in four turns, with a maximum of 953 output tokens in any turn under a 4,096-token cap. Thus 8,192 is conservative headroom for the changed candidate/default reasoning behavior, not evidence that those older coding tasks needed a larger cap.

Crucially, `bench-v3-r2 --max-tokens` only controls coding turns. Text tasks read `task['max_tokens']`. The optional new `agentic-tasks-headroom.json` therefore preserves every prompt, oracle, tool task and split, changing only general text caps **1,024→4,096** and reasoning text caps **4,096→8,192**. This is a new benchmark-input revision; compare fresh runs using the same file, not a silently altered historical baseline. No cap guarantees natural completion. Length finishes remain failures/inconclusive evidence and must not be scored as successful speed.

```bash
bash /workspace/ripple-opt/matrix-plan-002/commands.sh agentic-tuning-c1
bash /workspace/ripple-opt/matrix-plan-002/commands.sh agentic-heldout-c2
```

Each invocation contains twelve tasks: four general, four reasoning and four actual coding/tool loops. Together they run twenty-four tasks, at most eighty model turns under the eight-turn bound, plus real tool execution. Keep the held-out run for validation after choosing the candidate; do not tune repeatedly against it. These commands are additional to the seven-group speed matrix, and their per-turn 600-second timeouts do not provide a short whole-suite deadline. The primary agent should allocate 10–20 minutes initially, inspect progress and defer the held-out suite if the goal deadline cannot accommodate it. Use category-specific filtering or a separately documented stop if a runaway task consumes that allocation; do not delete the failure.

Small general outputs and many short tool turns cannot yield a sustained 512-token interval. Preserve these as functional tests and report partial measured-turn coverage honestly; do not pad them to make a speed gate pass. The separate longer speed cases supply sustained general/code measurements. Agentic c2 qualification additionally requires observed same-category output overlap; a mixed suite may have overall overlap without complete category coverage. Tool execution and idle time belong in supporting task-wall metrics, not active-generation TPS.
