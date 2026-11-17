# Width15 improves general output; long reasoning remains mixed

Same-pod 023 is a strong candidate for general output and this coding C2 task. It is not a universal speed winner or a completed final deployment validation. Preserve016 as the width7 reference. Coding C1 on023 exhausted8192 output tokens and is **inconclusive, excluded from ranking**.

The only command differences are speculative width7→15 and graph capture sizes `[1,2,8,16]`→`[1,2,8,16,32]`. Environment dictionaries match. Target mixed Red Hat NVFP4/FP8 weights, FP8 target KV, FP8 per-channel draft weights, BF16 draft KV, batch budget and memory fraction remain fixed. The pinned comparator validates shared model/tokenizer, measurement and sampling controls. All11 corresponding actual request files are byte-identical. Every corresponding reasoning output differs. General final answer bytes match; most other final bytes differ despite passing their saved oracles.

| Matched workload / primary metric |016 TPS|023 TPS|Change|Completion tokens016→023|
|---|---:|---:|---:|---|
| General C1, output after first burst |171.597|268.246|+56.32%|5249→5054|
| General C2, aggregate output |334.168|436.345|+30.58%|4980/5029→5246/4189|
| Short reasoning C1, reasoning interior |96.652|99.223|+2.66%|5226→5522|
| Coding C2, aggregate output |202.583|263.739|+30.19%|5287/6984→5607/5464|
| Long cold C2, aggregate reasoning |84.202|91.665|+8.86%|6563/2761→3841/4639|
| Long exact replay C2, aggregate reasoning |143.950|151.417|+5.19%|7024/4947→4386/4449|

These are finite observed task results, one trial per condition. General/code rates include reasoning and final output; reasoning rows use the frozen interior reasoning interval with mixed-boundary exclusion. All qualifying rows finish naturally, pass the original frozen semantic evaluator, pass freshly recomputed strict raw-stream accounting, and retain memory/cache/concurrency gates. **No While evaluator override was needed for either coding C2 run.** The failed coding C1 report remains in the package with no qualified ratio.

General C1's first512 output rate also rises133.919→202.593 TPS. Its generated reasoning differs, so this corroborates the observed workload gain without proving an identical-output kernel speedup. General C2's lane rates rise172.292/167.904→243.132/247.261 TPS. Its overlap fraction actually falls96.5%→78.1% as its outputs become less balanced; aggregate gain is therefore smaller than the lane gains.

Short reasoning's whole-block gain is small and its first512 rate falls103.049→93.619 TPS. It does not establish a consistently faster reasoning configuration. Coding C2's lane rates rise119.172/115.320→133.712/135.535 TPS. More balanced output lengths increase overlap73.2%→95.9% and shorten the one-lane tail16.155→1.661 seconds, contributing to its larger aggregate gain.

## Long-context interpretation

Both long prompts have114544/114543 input tokens, with16384 output allowance. This is the reasoning workload at the128K context setting, not the separate near-full capacity fixture. The corresponding cold and replay payloads match exactly within each run and across runs. Both cold resets and replay counter/process-continuity checks pass.

| Condition/run |Lane reasoning TPS|Both spans / union seconds|Both fraction|One-lane lead / tail seconds|Lane rates inside common overlap|
|---|---|---|---:|---|---|
| Cold016 |89.987 /41.803|27.639 /109.439|25.3%|37.117 /44.683|72.87 /82.47|
| Cold023 |73.236 /50.231|51.641 /91.278|56.6%|37.476 /2.161|73.33 /76.29|
| Replay016 |84.575 /79.936|61.161 /82.341|74.3%|0.030 /21.150|81.99 /79.95|
| Replay023 |80.706 /76.247|53.664 /57.616|93.1%|0.043 /3.909|80.74 /75.20|

**Both full-lane replay reasoning rates fall, despite the higher aggregate.** The more balanced, shorter outputs substantially change overlap and the trailing interval. Cold lane0 falls while lane1 rises; common-overlap lane1 also falls. The long aggregate gains do not establish faster per-stream decode or an attention/kernel improvement.

Cold first-output times are effectively unchanged:016 lane0/1=73.047/35.766 seconds,023=73.398/35.768. The leading lane's first512 reasoning remains slow13.440→13.545 TPS while the other request prefills. Excluding each request's own prefill does not remove interference from the other request. Replay first-output times are0.611/0.615 versus0.603/0.598 seconds. Both runs record228864 aggregate device-prefix hits for229087 queried tokens. Per-lane cached-token details remain unavailable; group counters do not prove complete retention of both individual prefixes.

The overlap reader uses actual cumulative observations strictly within the mutual interval, without interpolation. Different endpoint coverage and generation paths remain explicit. Whole-block rates are the ranking measurements; these shared windows explain overlap effects rather than replace the measurement definition.

## Capacity, memory and feature evidence

The archived strict capacity audit is recomputed from summary plus raw telemetry and matches exactly. Both023 requests report128992/128991 prompt tokens and2048 generated tokens, totals131040/131039. Their actual message hashes differ. Final raw SSE usage matches saved response and summary for each lane. 023 has10.564208 seconds of output overlap,39 correlated telemetry samples with two running requests and zero measured preemptions.

The capacity harness uses final-only usage. It lacks continuous per-burst counters, so the speed analyzer correctly reports those counters unavailable; no capacity decode-rate or continuous accounting pass is claimed. This does not change the existing capacity gate based on final usage, overlapping output intervals, correlated running gauges and zero measured preemptions. Its forced-length retrieval-answer field is false and remains false. Correct natural long reasoning is separate; held-out retrieval validation remains pending.

All8907 complete023 guard samples use NVML total-minus-free accounting. The maximum exactly matches the stopped guard state: **68,336,484,352 bytes**, below70,000,000,000. Control016's18458 samples similarly match68,529,422,336 bytes. Both owned servers exit0. Sampling cannot exclude shorter transient peaks, and this does not prove eventual72GB-card reliability or throughput. Lower memory is not scored as a benefit.

Both archives pass four ordinary feature probes: plain streaming, nested JSON schema, schema enforcement against a conflicting prompt, and actual tool execution with follow-up. These ordinary probes do not substitute for final validation of explicit thinking-plus-schema with the optional parser plugin at width15. 023 also lacks the complete real-agentic matrix, reasoning32K and short-reasoning C2 stages, and fresh held-out tests. Therefore full-candidate qualification remains false.

## Speculation and evidence limits

Speculative counters are active, but scoped to the entire request. On general C1, verification rounds fall762→456, accepted draft tokens4486→4597, and proposed/verified tokens5334→6840; reported mean accepted length rises6.887→11.081 while acceptance fraction falls84.1%→67.2%. On short reasoning, rounds1341→1348, accepted3885→4173 and proposed/verified9387→20220 illustrate that wider drafting can spend more verification work for little observed whole-block gain. None of these are reasoning-phase acceptance measurements or a speculation-on/off speedup.

Both runs use a600W power limit and12481MHz memory clock in the observed task intervals. Temperature/history and sampled SM clocks differ; for example general C1 median SM clock2422→2317MHz and warm long2407→2400MHz. These samples neither isolate nor correct timing causes. No cross-pod ranking, statistical repeatability, universal winner, or new oracle execution is claimed.

`analysis.json` preserves strict report bindings, fresh strict checks, original quality results, actual request/output hashes, cache proofs, whole-request speculation, operating state and overlap. `extra-audit.json` binds cold/replay payloads and capacity final usage with its explicit continuous-accounting limitation. Comparator reports retain the failed C1 case. Raw archives are unchanged. 023 archive commit is `2cdb309a2618be37f13800c0741f2ce3370cc103`, and its recorded deployed source commit is `b5189d39794dd28f83dbd8d6b0b6b428b7eb8967`.

## Offline reproduction

Use a fresh copy of the analysis directory containing only the two Python source files; the analyzer deliberately refuses existing output. Source paths below are from the workspace root. Use the actual deployed cache-helper byte version: a Git newline-normalized copy with a different digest is rejected. Exact helper/code hashes are checked by the analyzer. No endpoint, tokenizer, model, generated tool/code execution or GPU access occurs.

```powershell
$env:UV_CACHE_DIR=(Join-Path (Get-Location) 'work/fp8-profile017/.uv-cache')
& 'C:/Users/Jason/.local/bin/uv.exe' run --no-project --python outputs/compatibility/draft-fp8-integration-v001/.venv/Scripts/python.exe -- python -B outputs/worktrees/fp8-profile/ripple-inference/research/023-width15-poda-analysis-v001/analyze_023.py --a outputs/worktrees/fp8-profile/ripple-inference/results/candidate-vllm-draft-fp8-matrix-016 --b outputs/worktrees/pod-a-prefill/ripple-inference/results/candidate-vllm-fp8-width15-poda-023 --cache-helper outputs/benchmark/cache-control-v002/run_cold_stage.py
& 'C:/Users/Jason/.local/bin/uv.exe' run --no-project --python outputs/compatibility/draft-fp8-integration-v001/.venv/Scripts/python.exe -- python -B outputs/worktrees/fp8-profile/ripple-inference/research/023-width15-poda-analysis-v001/audit_extra.py
```

Archive paths can be relocated using the two arguments; source-relative helper layout must be retained. The actual run above produced six qualified comparisons plus the retained capped comparison, recomputed all14 stage-side strict reports, rebound both capacity audits and all four capacity final-usage streams, and verified all eleven cross-run plus four within-run replay request identities.
