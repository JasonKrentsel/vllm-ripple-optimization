# Keep native draft attention after the025 bridge

Independent offline comparison confirms025 is a negative draft-backend trial. Keep023 as the matched width15 control. The sole command change is `attention_backend:"FLASHINFER"` inside the draft speculative configuration; environment dictionaries match. Width15, graph coverage, target format/FP8 KV, FP8 per-channel draft weights and **BF16 draft KV** remain unchanged. FP8 draft KV was not tested and is not declared unsupported.

| Matched stage / primary metric |023 TPS|025 TPS|Change|Completion tokens023→025|
|---|---:|---:|---:|---|
| General C1, output after first burst |268.246|258.127|−3.77%|5054→5054|
| Short reasoning C1, reasoning interior |99.223|93.902|−5.36%|5522→5522|
| Long cold C2, aggregate reasoning |91.665|92.847|+1.29%|3841/4639→3841/4842|
| Long exact replay C2, aggregate reasoning |151.417|152.224|+0.53%|4386/4449→4271/4333|

All six actual request files match byte for byte across runs. Both short **entire generated message objects match**, including reasoning and final content. All four comparisons pass the original semantic, memory, strict stream and cache/overlap gates. Eight stage-side strict reports were independently recomputed from raw SSE and rebound to the saved reports. No model, tokenizer, endpoint, generated-code or oracle execution occurred.

General first512 output TPS falls202.593→200.086. Short reasoning first512 falls93.619→86.435. The unchanged short outputs remove the obvious output-trajectory confound, but this remains one measurement per condition without statistical uncertainty or an isolated causal attribution. Whole-request speculation differs slightly: general rounds456→454, accepted4597→4599, proposals/verified6840→6810; reasoning rounds1348→1366, accepted4173→4155, proposals/verified20220→20490. These are not reasoning-phase acceptance measurements or a speculation-on/off comparison.

## Long-context findings

| Condition/run |Lane reasoning TPS|Both spans / union seconds|Overlap fraction|One-lane lead / tail seconds|Rates strictly inside common overlap|
|---|---|---|---:|---|---|
| Cold023 |73.236 /50.231|51.641 /91.278|56.58%|37.476 /2.161|73.33 /76.29|
| Cold025 |72.233 /51.844|52.358 /92.238|56.76%|37.633 /2.246|72.34 /79.59|
| Replay023 |80.706 /76.247|53.664 /57.616|93.14%|0.043 /3.909|80.74 /75.20|
| Replay025 |75.502 /82.152|52.074 /55.760|93.39%|0.055 /3.631|75.02 /82.08|

Cold lane0 also has an identical entire generated message and declines73.236→72.233 TPS. Cold lane1 has a different reasoning trajectory and improves; its final content matches. Both warm reasoning trajectories differ; one lane slows while the other accelerates. Overlap fractions are similar here, so the tiny aggregate changes do not establish a robust benefit. The shared-window reader retains actual cumulative observations, boundary exclusions and no interpolation.

Cold first-output times are73.398/35.768 versus73.773/35.973 seconds. Replay is0.603/0.598 versus0.616/0.634 seconds. The long prompts have114544/114543 input tokens and16384 output allowance. All cold/replay payloads within each run also match exactly; original reset, process continuity and prefix-counter checks pass. Per-lane cached-token proof remains unavailable. Natural long quality does not substitute for a separate near-full two-request capacity test.

## Runtime scope and decision

The full025 guard contains5846 samples, all using NVML total-minus-free accounting; its peak exactly matches the stopped guard state: **67,856,236,544 bytes**, below70,000,000,000. Both owned servers exited0. The lower footprint has no optimization credit. Sampled evidence cannot exclude shorter transients or prove behavior on a72GB card.

All four ordinary025 feature probes pass: plain streaming, nested schema, schema enforcement against a conflicting prompt, and actual tool execution/follow-up. **025 has no separate strict near-full capacity run, coding suite, real-agentic suite or final held-out validation. Full deployment qualification is false.** Explicit reasoning-plus-schema at width15 remains separate final feature work.

025 server log lines85–87 report resolved SM120 XQA decode selections for target FP8 and draft BF16, followed by the lack of in-place draft metadata update and eager rebuilding. Line100 also records the noncausal draft attention warning. This is dispatch/setup evidence, not a node-level profile establishing the exact time spent in each draft kernel. The eager metadata warning is a plausible cost, not a measured explanation of the regression. No patch was attempted.

Do not promote025 or invest the remaining budget in an FP8 draft-KV follow-up: both matched short outputs regress, long aggregate changes are small/mixed, and the earlier width7 long trace bounded draft attention to5.735% of cycle time. That profile share is not a measured025 width15 share. Final native-backend feature validation has higher priority.

`analysis.json` contains exact message/request hashes, fresh strict checks, original quality, measured windows, whole-request speculation, overlap, operating state and whole-run memory evidence. `compare-*` retains the unchanged pinned comparator output. `SOURCE.json` records the adaptation from the023 analyzer; all source, report and CSV bytes are covered by `MANIFEST.json` and scoped Git byte-preservation attributes. The original archives are unchanged. Source-supported FP8 exclusions are in `FP8-BACKEND-EXCLUSIONS.md`; they are not new GPU test results.

## Reproduce offline

Use a fresh copy of this package containing only its Python source. The analyzer refuses existing outputs. Run through the existing CPU-only uv environment from the workspace root; preserve the deployed cache-helper byte version with its checked hash.

```powershell
$env:UV_CACHE_DIR=(Join-Path (Get-Location) 'work/fp8-profile017/.uv-cache')
& 'C:/Users/Jason/.local/bin/uv.exe' run --no-project --python outputs/compatibility/draft-fp8-integration-v001/.venv/Scripts/python.exe -- python -B outputs/worktrees/fp8-profile/ripple-inference/research/025-draft-backend-analysis-v001/analyze_025.py --a outputs/worktrees/pod-a-prefill/ripple-inference/results/candidate-vllm-fp8-width15-poda-023 --b outputs/worktrees/pod-a-prefill/ripple-inference/results/candidate-vllm-width15-draft-flashinfer-bf16-025 --cache-helper outputs/benchmark/cache-control-v002/run_cold_stage.py
```

The archive roots can be relocated through arguments; retain the source-relative helper layout. All rates exclude the first output burst or the frozen reasoning boundaries as appropriate. They are elapsed streamed output rates and include interference from any concurrent prefill or scheduling stalls.
