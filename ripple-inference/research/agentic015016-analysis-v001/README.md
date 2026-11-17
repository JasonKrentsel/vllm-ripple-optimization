# Agentic015/016 analysis package

This package is a read-only analysis of saved experiments. It never calls an inference endpoint, executes generated code/tools, changes a server, or edits the canonical repository.

The completed comparison is in `AGENTIC-015-016.md/.json`, backed by `paired-agentic015-016-reviewed/report.json`. Coding improves 6.56% at C1 and 10.75% aggregate at C2; reasoning improves 5.12% at C1 and 2.06% aggregate at C2. These category comparisons require the separately recorded effective server/model/template/default equivalence. All four full suites remain 10/12 and unqualified for an overall ranking. The unchanged C1 trajectories match after ignoring only runtime tool-call IDs; C2 trajectories differ. The fixed-pair matrix below has mixed C2 results, so this is not a universal FP8-draft winner claim.

## Clean 015 agentic baseline

Both suites finish **10/12**. Coding and reasoning pass 4/4 each; general passes 2/4. Neither complete suite qualifies for an overall speed ranking.

| Category / primary phase |C1 qualified TPS|C2 qualified aggregate TPS|Primary measured turns C1/C2|512-window turns C1/C2|Actual tool executions C1/C2|
|---|---:|---:|---|---|---|
|Coding, after initial burst|116.216|149.234|16/16 and16/16|2/16 and2/16|12 and12|
|Reasoning, interior only|113.723|216.524|4/4 and4/4|3/4 and3/4|0 and0|
|General|Unqualified|Unqualified|4/4 and4/4|0/4 and0/4|0 and0|

Each coding suite contains four actual read→write→test→final-answer loops: 16 assistant requests, 12 recorded tool executions, and four final external test validations. All 48 saved requests across the two suites have raw cumulative-usage analysis consistent with the frozen recorded metrics. The reader verifies the actual initial task/tool/sampling inputs, the exact assistant/tool feedback appended into every later request, saved read results against the hashed initial exercise and preceding writes, final repository content, and test-spec inputs. It does not rerun arbitrary generated code.

Coding's separate reasoning-only coverage is **5/14 expected turns at C1 and 6/14 at C2**; two additional turns at each concurrency have no reasoning phase. It is incomplete and receives no full-category reasoning-only ranking. General responses total only 67 tokens at C1 and 105 at C2; individual responses range 6–42 and 6–80 tokens. Their short observed intervals cannot establish sustained 512-token output speed, even aside from quality failures.

The exact failed IDs remain:

- `general_field_projection`: both runs include east-region `birch:Ada` and omit west-region `iris:Li`; a content error.
- `general_time_order`: C1 gives the wrong final ordering and extra prose. C2 eventually includes correct `A,C,B,D` but adds explanatory prose, violating the requested exact output. The strict failure is preserved.

All these requests end naturally; increasing output caps does not explain away these failures. No task is removed or regraded. All four coding validators and four reasoning validators pass in each suite, under this fixed small tuning set; this is not broad model-quality validation.

C2 coding output spans overlap 8.109 seconds; reasoning interiors overlap 22.598 seconds. Telemetry observes two running requests and zero measured preemptions. Both suites' sampled NVML total-minus-free peak is 68,144,267,264 bytes. Memory is a qualification constraint. The primary rates divide observed cumulative-token deltas by union of active output intervals; task/tool/prefill gaps are outside that denominator. C2 rates are aggregate, rather than individual stream rates. Pooled per-turn, task-envelope and suite-wall metrics remain distinct in the JSON.

Cache resets occur once before each whole suite. Subsequent tool-history prefixes reuse cache: device cache-hit deltas are 9,984/19,926 queried tokens at C1 and 10,624/21,110 at C2. These are aggregate suite counters, not per-request cache claims. Comparing category rates requires the same suite order/concurrency/cache policy; the label does not mean every tool turn is cold.

Whole-request draft counts remain separate from reasoning timing:

| Category |C1 accepted/proposed/rounds|C2 accepted/proposed/rounds|
|---|---|---|
|Coding|2330/4081/583|2771/4998/714|
|Reasoning|5610/10031/1433|5750/9380/1340|
|General|48/105/15|83/126/18|

Counts are present for all 24 requests per suite. They do not establish phase-specific acceptance or speculation speedup.

## Reader and completed 016 comparison

`read_agentic.py` reuses pinned `bench-v3-r2/compare_runs.py`, strict stream analysis and category aggregation. It retains missing archives as `not_yet_archived`, malformed evidence as unavailable, and all failed tasks. The completed result is `paired-agentic015-016-reviewed/report.json` and `.md`; baseline-only and earlier intermediate analyses remain preserved. The exact command used these paths with a fresh output directory:

```powershell
python outputs/benchmark/agentic015016-analysis-v001/read_agentic.py --baseline outputs/vllm-ripple/ripple-inference/results/baseline-vllm-matrix-015 --candidate outputs/vllm-ripple/ripple-inference/results/candidate-vllm-draft-fp8-matrix-016 --harness-dir outputs/vllm-ripple/ripple-inference/bench-v3-r2 --tasks-file outputs/benchmark/matrix-plan-003/agentic-tasks-headroom.json --cache-helper outputs/benchmark/cache-control-v002/run_cold_stage.py --output NEW_ANALYSIS_DIRECTORY
```

Use a fresh output directory. The original task/helper paths deliberately preserve deployed byte hashes: canonical checkout line-ending normalization changed those files' bytes. Harness analysis files match their pinned hashes. A supplied task file with altered bytes is rejected.

Across deployments, the unchanged comparator requires shared initial prompts/tool schemas/sampling/task/measurement identities. Each run's full generated tool-feedback chain is checked internally; later trajectories may legitimately differ. Exact request transcript and tool-input/result sequence equality is reported separately, together with completion lengths. Category ratios require both category quality/accounting/memory controls. General/full-suite ratios stay unavailable when those gates fail. The agentic manifests do not bind a server-input manifest, so **server/model/template/default equivalence is an explicit external prerequisite** rather than a fabricated hash proof. Source/input compatibility by itself does not validate a running engine.

Eight focused CPU tests cover tool-call/result binding, initial file state and write effects, missing versus invalid data, cache-helper runtime errors, quality/control ratio suppression, nonfinite diagnostics, and strict no-interpolation overlap windows. All four real 015/016 suites additionally pass the full offline audit of 96 raw streams and tool histories. `summarize_agentic.py` formats the completed report and compares request/assistant-message hashes with only runtime tool-call IDs removed. Quality uses saved frozen-harness validators; the reader does not independently execute generated code/oracles or reconstruct response text from SSE. No benchmark code was modified.

## Full matrix and overlap addenda

`FULL-MATRIX-015-016.md/.json` summarizes the eight main frozen speed-matrix comparisons and separately rebinds the reviewed replay helper's cold/warm strict reports. All main actual request files match by lane; the c1 output bytes also match. Run 016 improves the three c1 measurements but regresses in coding c2, 32K reasoning c2 and 128K reasoning c2 aggregate TPS. Most c2 output trajectories differ. No universal FP8-draft winner is claimed.

`C2-OVERLAP-015-016.md/.json` is descriptive analysis of 20 existing raw streams. It preserves primary whole-block/aggregate results, reports both-span versus union duration, lead/tail durations, output-count imbalance, and lane rates from actual cumulative observations strictly inside common overlap. It excludes mixed/boundary reasoning bursts and performs no interpolation. These are client-observed finite-pair windows, not steady-state/kernel timing. Both whole-output and reasoning-only views are retained.

For coding c2, overlap fraction drops 94.5%→73.2% and tail grows 3.00→16.16 seconds. For 128K reasoning, overlap drops 61.5%→25.3%, the leading single-span period stays about 37 seconds, and tail grows 3.77→44.64 seconds. During mutual reasoning, the 128K lane rates are 74.33/79.59 versus 72.90/82.50 TPS. These observations expose overlap/trajectory differences without assigning a causal kernel explanation.
