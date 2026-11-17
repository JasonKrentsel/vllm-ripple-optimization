# Agentic benchmark v3-r4-isinstance

This version adds only `isinstance` to the safe builtin set of the v3-r3 worker. The transport, token accounting, fixtures, tool routing, execution bounds and caps are unchanged. See [the reviewed evaluator correction](../research/evaluator-isinstance-v001/README.md). Run this directory's `ripple_bench.py`; its sibling worker is selected through `__file__`. The inherited manifest label remains `3-r3-while` because the runner bytes are unchanged; the new directory, source closure and worker hash identify this version. The documentation below describes the parent.

# Agentic benchmark v3-r3-while

This version adds permitted `ast.While` support to the restricted Python worker. All existing execution bounds remain in place. See [the evaluator report](../research/evaluator-while-v001/README.md) for the exact change, equal offline revalidation, and final-run source closure. Use `bench-v3-r3-while/ripple_bench.py` with a fresh output directory. The inherited v3-r2 documentation below describes the remaining behavior; its statements about an unchanged worker apply to the older version.

---

# Agentic benchmark v3-r2: strict cumulative output speed

This is a separate, local-only revision of staged `bench-v3`; the original v3 and frozen `bench-v2` remain unchanged. Its CLI, tasks, actual tool execution, tool sandbox, and content-correctness checks are preserved. Every streaming request asks for `include_usage:true` and `continuous_usage_stats:true`. Invalid usage now produces controlled instrumentation errors instead of fabricated rates or an uncaught legacy arithmetic error. No GPU or server lifecycle action was performed while building it.

Copy all Python files and `origin-manifest.json` as one directory. Reuse the original benchmark's arguments, changing the script path to `bench-v3-r2/ripple_bench.py` and using a fresh output directory. Match engine, model, tasks file, split, output caps, maximum turns, temperature, and concurrency between compared runs. Existing commands for `smoke`, `bench`, `capacity`, and `long-quality` still work. Only the `bench` mode adds task/category speed exports.

The benchmark retains the original read-file, write-file, run-tests and final-answer loop. Model-generated code is actually executed by the unchanged restricted worker. No scripted tool result replaces a live run. Tests use mocked model SSE to exercise this loop locally; they do not constitute a GPU benchmark.

## Recorded measurements

Each `response.json` has `metrics.cumulative_output_speed`. A strict validation wrapper surrounds the byte-identical frozen phase algorithm, preserved as `stream_speed_v1.py`. Its two phases are:

- `post_first_burst`: cumulative output-count change after the first observed burst, divided by its observed duration. Includes subsequent reasoning, final-content and tool-call output.
- `reasoning_inner`: cumulative-count change within the first reasoning block, excluding mixed reasoning/content/tool counts and the first and last pure reasoning counter observations. Prefill and final answers are outside this interval.

Duplicate counts are not summed. A valid bounded integer final completion count must reconcile with the last supplied usage; it is never inferred when absent. Semantic output must carry the requested cumulative counters. Decreasing counts, nonfinite/nonmonotonic timestamps, invalid durations, or nonfinite rates fail instrumentation. The Client also validates counts against the request's output cap before performing legacy divisions. Raw streams and supplied usage remain preserved, while invalid derived rates are null. Aggregation independently requires valid reconciled usage and finite positive intervals/rates.

A one-burst response has no measurable generation interval. Both phases retain a first window reaching 512 tokens with its actual endpoint/overshoot; no interpolation is used. Whole-request draft counters are unchanged and are never assigned to a phase.

The old `generation_span_normalized_tps` is preserved for compatibility and remains explicitly marked as a burst-biased estimate. Use the new cumulative metrics for output-speed claims.

## Task, category and concurrency reporting

`summary.json.measured_output_speed` and the separate `output-speed.json` provide all-task and per-category reporting. `output-speed-turns.csv` contains every turn; `output-speed-categories.csv` is a compact category table.

| Metric | Numerator | Denominator |
|---|---|---|
| `aggregate_active_output_tps` | Sum of observed phase-token deltas | Union of observed phase intervals; no double-counting overlapping time |
| `pooled_per_turn_output_tps` | Same observed deltas | Sum of each turn's generation duration; overlapping durations count separately |
| `observed_tokens_per_generation_envelope_second` | Same observed deltas | Time from first selected phase start to last selected phase end, including gaps |
| `actual_completion_tokens_per_task_wall_envelope_second` | All server-reported completion tokens | Task/category wall envelope, including prefill and actual tool execution/idle |
| `actual_completion_tokens_per_suite_wall_second` | All server-reported completion tokens | Whole suite wall time, including final validation, executor overhead and telemetry settling |

Category envelopes can include interleaved work from other categories; they are not category-only GPU service time. The preserved legacy task timer ends before the final external validation pass, whereas suite wall time includes that pass. Tool execution durations and their union are reported separately; do not subtract their sum from generation time because other requests may generate while one task uses a tool.

Concurrency-two reporting includes the maximum overlapping observed output spans and seconds with at least two spans. Positive measured overlap is required for the category's c2 qualification. This is client-observed overlap, not an independent claim about simultaneous GPU kernel execution. A mixed-category c2 run can have overlapping requests overall but no overlap within one category; that category remains unqualified for c2 speed.

## Qualification and missing coverage

Original task/benchmark pass semantics remain unchanged. A separate `primary_speed_ranking_eligible` requires all task correctness checks, complete interval coverage for the selected phase, at least one measured 512-token window, requested concurrency overlap, and the complete under-limit NVML memory gate. Reasoning categories use `reasoning_inner`; other categories use `post_first_burst`.

Some original general prompts and small tool turns produce too few tokens or only one SSE burst. Those turns remain listed under `unmeasured_turns`; they are not silently deleted. An incomplete category can still show an explicitly scoped rate for its measured spans, but its complete-coverage and qualified rates remain null. Use the separate longer useful-generation speed fixtures to measure sustained general/code throughput; do not pad actual tool responses or alter task quality gates to obtain a passing speed number.

Per-task artifacts are written before suite memory qualification, so their local speed eligibility is provisional/false with `memory_gate_pass:null`. The final suite/category output-speed report applies measured memory and concurrency gates. A failed task remains included in raw measurements and keeps its original failed status.

## Reproducibility and checks

The run manifest records harness version `3-r2`, hashes all staged Python files and the origin manifest, and hashes available local tokenizer/template files. The origin manifest records frozen v2 and parent v3 provenance. `fixtures.py`, `tool_worker.py`, `engine_metrics.py`, `telemetry.py`, and `long_context.py` remain byte-identical to v2; `stream_speed_v1.py` remains byte-identical to the frozen speed harness.

`compare_runs.py` now matches recorded workload, measurement, tokenizer and provenance hashes by content role rather than absolute path. It also checks each task's actual initial messages, tool schema and sampling payload. Missing evidence, changed task/analyzer bytes, or altered initial requests suppress matched ratios. Subsequent generated tool calls/results may legitimately diverge and are preserved rather than required to match. Served model names, the engine-specific speculation-statistics request flag, and explicitly recorded server configuration files are allowed differences and are reported. Matching local tokenizer files does not establish server-side template, default, or model-weight equivalence; that remains external deployment evidence.

Forty-six CPU tests passed: the previous 35 plus eleven regression/identity tests covering missing final counts, oversized and malformed usage, NaN/reversed timestamps, independent aggregator rejection, path relocation/dot segments, altered task/analyzer/initial payload content, missing evidence, and allowed server differences. The tests include an actual four-turn Client/read/write/test/final loop with the real restricted code worker. The suite is portable within the staged directory and requires no remote endpoint:

```text
python -m unittest discover -s bench-v3-r2 -p "test*.py" -v
```

Existing optional runtime dependencies remain unchanged: a local `transformers` tokenizer when requested, `jsonschema` for schema verification when available, and `pynvml` for primary memory telemetry. This task installed nothing.
