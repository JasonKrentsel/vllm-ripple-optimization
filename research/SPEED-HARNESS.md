# Standalone output-speed and natural-reasoning harness

Code: `work/speed-bench/`. Fresh reasoning cases and CPU oracles: `work/reasoning-cases/`. Both directories must be uploaded as siblings of the unchanged `bench-v2/`; the optional coding workload uses sibling `bench-expanded/tasks.json`. Eight local CPU tests pass, including real oracle and constrained Python-worker execution. No endpoint or GPU was contacted during implementation.

## Immediate long-reasoning experiment

```bash
python speed-bench/run_speed.py \
  --engine sglang --base-url http://127.0.0.1:8001 --model ripple \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --api-key-env VLLM_API_KEY \
  --categories reasoning --contexts short --concurrencies 1 --max-cases 1 \
  --output NEW-RUN-DIRECTORY
```

The first task is `reasoning_domino_profile`, a blocked-board tiling count with an exact independent oracle. The other cases are resource-constrained scheduling with a verifiable optimal witness and modular minimization. Requests use temperature 0 and the fixture's natural 16384-token output cap; **no minimum length, ignored EOS, constrained-output grammar, or artificial reasoning padding is applied by default**. Only task messages are sent; oracle parameters and expected answers stay evaluator-side. Natural reasoning may still be short, incorrect, or truncated; the harness reports that outcome honestly.

To select a longer qualifying trace, increase `--max-cases` to try the three fixed cases or set a larger `--min-reasoning-tokens` threshold. That threshold controls measurement eligibility; it does not force the model to generate more. `--max-output-tokens` can change the cap for a newly prepared run, but keep it identical across compared configurations.

Each run saves `prepared-cases.json`. Reuse it for the same task/prompt/output reserve across speculation-on/off and engine/backend candidates:

```bash
python speed-bench/run_speed.py \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --tokenizer EXISTING-LOCAL-TOKENIZER --api-key-env VLLM_API_KEY \
  --prepared FIRST-RUN/prepared-cases.json \
  --categories reasoning --contexts short --concurrencies 1 --max-cases 1 \
  --output NEW-MATCHED-RUN
```

The primary owns launch configuration and speculation enablement; the client never changes either. Preserve a server manifest using `--server-manifest PATH`. Record the cache condition with `--cache-label`; this script performs no cache reset. Prepared groups are filtered by category/context/concurrency and limited by `--max-cases`; their saved messages and caps remain authoritative. `--prepare-only` performs tokenizer/fixture preparation without contacting an endpoint.

## Reasoning-only speed definition

Both engines receive `stream_options:{include_usage:true,continuous_usage_stats:true}`. These are cumulative output-token counts. Identical counts repeated on split reasoning/content events are deduplicated; counts are never summed. `completion_tokens` already includes reasoning tokens, so the latter are not added again.

The reasoning metric uses the first reasoning block only. It excludes:

- All prompt prefill and time before reasoning begins.
- Any count shared by reasoning and final-content/tool fragments.
- The first and last reasoning-only counter points, removing conservative boundary bursts.
- Final-answer generation and all later content.

For the remaining interior, the primary phase rate is `(last cumulative count - first cumulative count) / (last observation time - first observation time)`. The report retains the exact counted tokens and interval duration. It does not retokenize reasoning text to invent per-phase timing. Counter absence, decreases, disagreement with final usage, or too few interior points makes the rate unavailable.

`primary_phase_tps` in each request's `speed-result.json` is reasoning-interior TPS for reasoning tasks. `speed.reasoning_inner` retains counts, start/end times, duration, rate, and a fixed-target inner window. `server_reasoning_tokens`, `reasoning_character_count`, `quality`, and `truncated` sit alongside it. Whole-request speculative metrics remain whole-request metrics; **no accepted/proposed counters are attributed to the reasoning phase** without actual phase instrumentation.

The fixed-target window defaults to 512 counted tokens. Its end is the first cumulative observation reaching that target; a multi-token burst can overshoot. The actual counted window is reported, without interpolation or a claim to know the timestamp of an individual token inside a burst. Default reasoning eligibility also requires at least 1024 measured interior tokens. These are client-observed delivery rates, not kernel/device timings; parser buffering and boundary uncertainty remain documented.

## General/code and context matrix

`--categories general,reasoning,coding` adds a 96-record catalog normalization task and a four-function utility repair module. General correctness is exact output matching; generated Python is validated and executed through the existing restricted worker against 80 deterministic cases. This coding speed workload is module generation, while the existing agentic suite separately checks actual read/edit/test tool loops.

Use `--concurrencies 1,2` and `--contexts short,8k,32k,128k`. `--max-cases` limits category/task/context/concurrency/repeat groups; each group contains one or two requests. Start with a small selected matrix rather than launching every combination at once.

Context labels are explicit:

| Label | Input construction |
|---|---|
| short | Original task plus a deterministic independent archive ID |
| 8k | Prompt fitted near 8192 tokens |
| 32k | Prompt fitted near 32768 tokens |
| 128k | Prompt target `131072 - output cap - 128`, so prompt plus output reserve fits the total window |

Padding uses complete irrelevant background records followed by the unchanged task. This measures context-dependent speed; it is not the separate three-position long-context retrieval-quality test. Independent seeds prevent two concurrent requests sharing a long prefix. All actual local/server prompt and output counts are retained. There is no request beyond the 131072-token total limit.

## Aggregate throughput and qualification

At concurrency 2, the report includes:

- Aggregate response-wall output TPS, which includes prefill and scheduling.
- Aggregate active generation or reasoning-interior TPS, dividing counted phase tokens by the union of phase intervals.
- The calendar-envelope rate, which also includes gaps between those intervals.
- Actual phase overlap, without claiming simultaneous execution from two submitted HTTP requests alone.

For reasoning, `primary_aggregate_phase_tps` selects the reasoning-interior aggregate. For general/code it selects post-first-burst output throughput. Correct natural final answers, sufficient measured windows, positive phase overlap at concurrency 2, and complete NVML memory evidence gate `speed_ranking_eligible`. A truncated reasoning trace remains inconclusive for task correctness even if it contains useful speed observations. The memory ceiling is a hard constraint; lower memory does not improve the ranking.

`--force-length` explicitly sets `min_tokens=cap` and `ignore_eos=true` within the already-validated total context. Such runs are labeled `forced_diagnostic`, retain `forced_length_completed`, and are never marked as a natural correctness/ranking pass. Use them only as separately labeled pressure/throughput diagnostics with independent quality evidence.

Raw request/response/stream records, oracle/test results, cumulative-count analysis, source/tokenizer/task/server hashes, and NVML telemetry are preserved. Keep the independent supervisor memory guard active; client sampling does not enforce a hard allocation bound. On transport failure or observed over-budget memory, the driver stops before launching further groups.
