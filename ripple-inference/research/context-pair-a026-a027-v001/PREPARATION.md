# Same-Pod-A comparison preparation

The completed utility stages can be inspected now. The full original and headroom context comparisons remain pending A027's final archive and clean stopped state. The checkpoint deliberately excludes mutable top-level state/server/GPU files; it cannot establish the final whole-run memory gate. No heldout request was consumed by this analysis.

The utility task has byte-identical actual requests on A026 and A027: 436 prompt tokens, a 16,384 output cap, natural completion, passing saved executable checks and valid strict stream/final-usage evidence. Both reasoning and final-code bytes differ. This is the older utility task with its own oracle, separate from the meaningful-context invoice cohort and the isinstance supplement.

| Observed metric | A026 standard width15 | A027 combined prefill |
|---|---:|---:|
| Completion tokens | 13,346 | 6,815 |
| Reasoning interior tokens | 12,956 | 6,419 |
| Reasoning interior duration | 98.3215 s | 52.9714 s |
| Reasoning interior tokens/s | 131.7718 | 121.1786 |
| First512 reasoning window, actual tokens | 514 | 512 |
| First512 reasoning window, duration | 4.67569 s | 4.62227 s |
| First512 reasoning window, tokens/s | 109.9302 | 110.7680 |
| Full output after first burst, tokens/s | 134.0865 | 125.8954 |

The combined prefill run finishes a much shorter natural trajectory sooner, but its full reasoning-block and output rates are lower in this sample. The initial512-token window is close. Do not substitute task duration or output length for decode tokens/s, or infer that these distinct generated trajectories isolate a kernel effect. The measured windows use actual cumulative counts and exclude ambiguous reasoning boundaries; they do not interpolate to exactly512 tokens.

Whole-request speculative counters are separate from those phase rates:

| Counter | A026 | A027 |
|---|---:|---:|
| Verification rounds | 2,399 | 1,319 |
| Accepted draft tokens | 10,946 | 5,496 |
| Proposed/verified draft tokens | 35,985 | 19,785 |
| Mean accepted length with nominal bonus | 5.5627 | 5.1668 |
| Accepted/proposed fraction | 30.4182% | 27.7786% |

The exact frozen input comparator, raw strict report binding, phase counts/durations, first windows, request/output hashes and source pins are retained in `utility-checkpoint-001/utility.json`. Its comparator's local eligibility result does not substitute for the final context, full-run memory, capacity or heldout gates. All counters above cover the whole request; no reasoning-only draft acceptance is claimed.

## Final context commands — prepare only until the final archive arrives

Run from the analysis worktree. Supply A027's **final stopped archive**, not `work/archive027-checkpoint`. Keep the existing checkpoint utility evidence unchanged.

```powershell
$runA026 = '../../vllm-ripple/ripple-inference/results/candidate-vllm-width15-persistent-026'
$runA027 = 'REPLACE_WITH_FINAL_ARCHIVE/candidate-vllm-width15-prefillfair-027'
foreach ($runPath in @($runA026, $runA027)) {
    $statePath = Join-Path $runPath 'state.json'
    if (-not (Test-Path -LiteralPath $statePath)) { throw 'Final state is required' }
    $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    if ($state.phase -ne 'server_exited' -or $state.exit_code -ne 0) {
        throw 'A clean final stopped archive is required'
    }
}
& .venv/Scripts/python.exe -B ripple-inference/research/context-comparison-v001/compare_context.py `
  --pair a026-a027 --a $runA026 --b $runA027 `
  --prepared-a work/context-reader-prepared-v002 --prepared-b work/context-reader-prepared-v002 `
  --source-lock ripple-inference/context-matrix-v001/source-lock.json `
  --cache-helper ../../benchmark/cache-control-v002/run_cold_stage.py `
  --model-manifest ripple-inference/environment/models.lock.json `
  --output ripple-inference/research/context-pair-a026-a027-v001/original
& .venv/Scripts/python.exe -B ripple-inference/research/context-headroom-comparison-v001/compare_headroom.py `
  --pair a026-a027 --a $runA026 --b $runA027 `
  --prepared-a work/context-headroom-reader-prepared-v001 --prepared-b work/context-headroom-reader-prepared-v001 `
  --original-prepared-a work/context-reader-prepared-v002 --original-prepared-b work/context-reader-prepared-v002 `
  --source-lock ripple-inference/context-matrix-v001/source-lock.json `
  --cache-helper ../../benchmark/cache-control-v002/run_cold_stage.py `
  --model-manifest ripple-inference/environment/models.lock.json `
  --output ripple-inference/research/context-pair-a026-a027-v001/headroom
```

The unchanged readers require exact source/prepared/controller/model/tokenizer bindings, reset/counter/process evidence, memory, quality, raw accounting and concurrent overlap. They preserve failed/capped groups and refuse existing output paths. After the final archive arrives, replay all76 context coding slots under both original and corrected workers using the unchanged reviewed revalidator into a fresh `results-003` directory. Preserve original4096 and selected16384 conditions and all previous reports. No cross-pod ratios are part of this same-A comparison.
