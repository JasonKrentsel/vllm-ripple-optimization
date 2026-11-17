# Resume analysis and exact long-prompt replay

The reviewed matrix reporter was run read-only against the canonical archived015 checkout. **Eight groups qualify; the original general4096 request remains capped and unqualified.** The complete nine-row report and raw qualification evidence are in `archived015-report/report.md` and `.json`. No historical label or result was edited.

| Workload | c1 primary output TPS | c2 aggregate active-output TPS |
|---|---:|---:|
| General, short,8192 cap |162.22|287.80|
| Coding, short |109.82|219.55|
| Reasoning, short |93.15|153.25|
| Reasoning,32K |—|148.72|
| Reasoning,128K window |—|102.63|

General/code primary metrics include all output after the first burst. The report separately includes reasoning-only rates for every lane. All accepted groups have natural correct outputs, strict reconciled cumulative usage, overlapping c2 phase intervals where applicable, successful recorded cache resets with zero observed device-prefix hits, and sampled NVML usage below70GB. These are one baseline's measurements, not candidate speedups. The long scheduling task is at the end of independent background text; it is not distributed retrieval. Its128K-window workload reserves16384 generation tokens and does not claim that its natural output fills the full window. Full server-lifetime guard/capacity proof remains separate from per-stage sampled memory.

Reporter command used from the workspace (explicit paths avoid its old checkout defaults):

```powershell
python outputs/benchmark/matrix-report-v001/report_matrix.py --run outputs/vllm-ripple/ripple-inference/results/baseline-vllm-matrix-015 --output outputs/benchmark/resume-analysis-v001/archived015-report --comparator-dir outputs/vllm-ripple/ripple-inference/speed-compare-v002 --cache-helper outputs/benchmark/cache-control-v002/run_cold_stage.py --plan outputs/vllm-ripple/ripple-inference/matrix-plan-003/matrix.json
```

The destination already exists; use a fresh path to repeat. The original cache helper was supplied deliberately: the canonical checkout normalized its CRLF bytes to LF, changing SHA256 while preserving text. It therefore differs from its deployed byte pin. Replay refuses that mismatch. Use the verified materialized experiment inputs or existing exact deployed files; do not weaken hash checks or rewrite old manifests.

`replay_long_pair.py` is a small vLLM-only orchestrator around the existing controller, plan and validator. It performs exactly one nonforcing prefix reset through unchanged `cache-control-v002`, runs one cold c2 long scheduling stage, and requires its strict validator/quality/memory gates. It then replays precisely the same prepared group through unchanged `commands.sh`, with no second reset, under a distinct cache label. Both actual JSON payloads must match lane-by-lane after execution; the whole prepared group, audited tokenizer files, frozen harness sources and server input manifest must remain unchanged. It never starts/stops a server or changes configuration. SGLang warm orchestration is outside this helper's validated scope.

Primary-agent command after uploading this package, with the existing loopback server and memory guard active:

```bash
/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python -B \
  /workspace/ripple-opt/resume-analysis-v001/replay_long_pair.py \
  --stage reasoning-128k-c2 \
  --root /workspace/ripple-opt \
  --plan /workspace/ripple-opt/matrix-plan-003 \
  --prepared-dir /workspace/ripple-opt/prepared/matrix-plan-003 \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --server-manifest /workspace/ripple-opt/runs/candidate-vllm-draft-fp8-matrix-016/inputs-manifest.json \
  --helper-file /workspace/ripple-opt/cache-control-v002/run_cold_stage.py \
  --validator-file /workspace/ripple-opt/cache-control-v002/validate_matrix_streams.py \
  --python /workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python \
  --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY \
  --output /workspace/ripple-opt/runs/candidate-vllm-draft-fp8-matrix-016/replay128k-c2-001
```

For the smaller rehearsal, change only `--stage reasoning-32k-c2` and choose a fresh `replay32k-c2-001` output. One invocation schedules four HTTP inference requests total: two concurrent cold requests, then two concurrent exact replays. Natural output cap is16384 each; no minimum output or forced EOS suppression is added. Existing stage timeout is900 seconds at32K or1200 at128K, per cold/replay stage. Stop or failure preserves its completed and partial artifacts; the helper never retries or overwrites.

The wrapper saves the unchanged cold controller output, both raw stage directories, separate strict reports/logs, full warm metrics before/after replay, exact payload hashes, observed prompt counts, and a summary. Cache labels remain distinct: cold `matrix002-local-cache-reset-per-group`; replay `matrix003-exact-prompt-replay-no-reset-after-cold`. Do not feed these through the engine comparator as if cache labels matched. Per-stage output speed, TTFT and lengths can be described side by side only after both strict gates pass; no speedup ratio is fabricated by this wrapper.

A completed replay is not automatically proof that both prompts were fully cached. Positive device cache-hit deltas are aggregate group evidence; per-lane `cached_tokens` is preserved when emitted, otherwise null. Baseline015/default configuration does not enable prompt-token details, so both-lane hit proof may remain unavailable. The summary deliberately distinguishes successful exact replay from observed positive hits. Zero hits produces `replay_completed_but_no_positive_hit_evidence`, not a warm-cache success claim. Every consecutive cold/warm metric snapshot must retain counter coverage and monotonic values; endpoint recovery cannot hide an intermediate decrease/reset. Counter increases after the child returns are flagged as delayed-update/traffic ambiguity. Process identities must also remain present and continuous. Counter stability cannot detect another client's bare prefix reset: exclusive inference/admin traffic is required. vLLM's development cache-reset route is not protected by its inference API key; use literal private loopback only.

Nine CPU tests use fake HTTP and fake workload execution, while invoking the real frozen strict-validator CLI. They check one reset, exact payload/label separation, no overwrite, refusal on busy server/false reset/process drift, strict failure, changed payload, missing counters, masked intermediate counter resets and honest zero-hit classification. No remote or GPU action was taken while authoring or reviewing this package.
