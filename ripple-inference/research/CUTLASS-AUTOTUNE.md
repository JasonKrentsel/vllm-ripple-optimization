# CUTLASS NVFP4 autotuning: already active

**Verdict:** enabling autotuning is not a new optimization for baseline 005. Exact vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72` defaults it on except at `-O0`, and the archived runtime log confirms it was enabled. Baseline 004 performed real searches; 005 reused their managed cache. A fresh retune is valid, but the primary has chosen to let cold baseline 014 supply it. Do not launch a separate duplicate candidate. The broader output-speed matrix remains higher priority; no speed gain is predicted.

The audit used FlashInfer 0.7.4 source at resolved commit `77039051b0be921788dc2784ec41423b558878ec`. The inspected source byte hashes and archived log hashes are in `AUTOTUNE-sources.json`. No GPU code or remote mutation was performed.

## Runtime evidence and shape coverage

Baseline 004 `server.log` records the autotune context from 22:05:30.017 to 22:05:41.276 on November 16: **11.259 seconds**, including a first-use JIT build during the sweep. It used managed directory `/root/.cache/flashinfer/autotune/v2/01b730f277a7731d` and completed 12-profile `fp4_gemm` progress sweeps. Duplicate progress-bar terminal records must not be counted as extra sweeps.

Baseline 005, lines 80–87, records the same environment directory, 24/24 entries preloaded, and a managed-cache hit for `CutlassFp4GemmRunner`. Its autotune context lasted 1.143 seconds. The token buckets were explicitly `(1,2,4,8,16,32,64,128,256,512,768,1024)`. The only skipped operation was `trtllm_batch_decode_mla`, due to the extensible KV cache; `fp4_gemm` was not skipped.

vLLM's warmup runs a 1024-token dummy input but passes the entire bucket list to FlashInfer with round-up enabled. FlashInfer's dynamic tensor specification enumerates the M buckets; it does not tune only M1024. **M8 and M16 are covered by the source and runtime bucket list**, matching width 8 target verification at request concurrency 1/2. The current archived cache was subsequently inspected: exactly 24 CUTLASS FP4 entries cover both MLP matrix shapes at all 12 buckets. This verifies current stored coverage. The earlier logs alone do not identify each winner or prove the current cache bytes existed unchanged during 005.

`compile_sizes` is not involved in this bucket builder. It must not be presented as a way to change these CUTLASS tactic searches.

## What is tuned

The target's selected `FlashInferCutlassNvFp4LinearKernel` explicitly calls `mm_fp4(backend="cutlass")`. It preserves W4A4 NVFP4 and the 128×4 swizzled scales. The FP8 projection implementation is unchanged. The runner enumerates **32 tactics**: eight tile configurations, each with swap-A/B on/off and DP/StreamK scheduling. Autotuning can change the tactic inside CUTLASS; it cannot select cuDNN, B12x, or a different precision under this explicit backend.

Tactic ID `4*t+j` selects tile index `t` from:

`128x32x64B, 128x32x128B, 128x64x64B, 128x64x128B, 128x128x64B, 128x128x128B, 256x128x64B, 128x256x64B`.

Within each tile, `j=0/1` is DP with swap true/false; `j=2/3` is StreamK with swap true/false. The fallback tactic `-1` is tile 128x128x128B, DP, swap false, equivalent to the configuration at ID 21 in this exact table.

The NVFP4 tuning config uses CUDA-graph timing with **cold L2**, one graph replay per sample, and the autotuner's default three warmups and ten measurement repeats. A profile enumerates candidate IDs and rejects failures; default values do not guarantee every tactic is valid. With 24 logical profiles and 32 IDs, there are up to 768 profile/tactic combinations before filtering. Graph construction, flushing, retries, and temporary allocations add work beyond that count. The prior 11.259-second window is an observation, not a time bound.

## Exact controls

| Control | Effect in this pin |
|---|---|
| `--kernel-config '{"enable_flashinfer_autotune":true}'` | Explicitly enables an already-default setting. The `--disable-flashinfer-autotune` CLI spelling is also referenced by the pinned warmup implementation. |
| `VLLM_FLASHINFER_AUTOTUNE_CACHE_DIR` | Supplies the managed-cache root directly. Highest placement precedence in the vLLM path. A new empty directory causes uncovered shapes to be tuned. |
| `FLASHINFER_AUTOTUNE_CACHE_DIR` | FlashInfer's root override when vLLM does not supply one. Otherwise the default is `FLASHINFER_CACHE_DIR/autotune`. |
| `VLLM_FLASHINFER_AUTOTUNE_SKIP_OPS` | Comma-separated op exclusions. Unset preserves the automatic exclusions; empty means skip nothing. Do not override the safe baseline list merely to retune FP4. |
| `FLASHINFER_AUTOTUNER_LOAD_FROM_FILE=1` | Legacy bundled configuration lookup outside tuning mode. It does not turn autotuning on; default 0. |
| `FLASHINFER_AUTOTUNE_TIMER` | Optional `globaltimer` or `cuda_event` override; otherwise detection chooses the timer. Leave unchanged for this trial. |

There is **no Boolean `VLLM_FLASHINFER_AUTOTUNE` environment setting** in the exact inspected env registry. There is no audited CLI/env control here for changing only M8/M16, the number of measurement repeats, or the cold-L2 policy. Those are API-level controls and are outside this config-only candidate.

## Cache provenance and verification

Managed cache identity contains FlashInfer version, `torch.version.cuda`, cuBLAS, cuDNN backend/frontend, CuTe-DSL stack version, GPU name, and cache schema. It does **not** establish the model revision, model weight hashes, complete source byte identity, GPU UUID, driver version, power/clock/temperature state, workload, or benchmark performance. Those belong in the experiment manifest. Environment directories use a 16-hex SHA256 prefix of canonical manifest JSON; entry filenames use 24 hex characters from the serialized key.

Keys encode operation, runner class, bucketed tensor shapes, and runner extras. This CUTLASS runner leaves extras empty. Persisted entries record the selected tactic and measurement policy. They do not retain all rejected-tactic timings. Preserve the original manifest and entries as exact bytes, even when using the inspection report.

`inspect_autotune_cache.py` uses only Python's standard library. It verifies environment/entry filename hashes, reads structured keys without `eval`, extracts M/N/K, maps IDs to the pinned tile/scheduler table, and optionally compares exact shared keys against an earlier report. It refuses to overwrite its output. Seven CPU fixture/config checks passed. The primary then archived the real node cache; this subagent verified its SHA256 and inspected 49 JSON files locally, without GPU execution. The report is `autotune-current-inspection/current-report.json`.

Primary-only read-only example:

```sh
python inspect_autotune_cache.py \
  --env-dir /root/.cache/flashinfer/autotune/v2/01b730f277a7731d \
  --output /workspace/ripple-opt/results/AUDIT_RUN/autotune-before.json
```

Run the same inspector against the new environment directory with `--compare <before-report>` after a retune. A changed cache ID proves a changed **stored** choice. To establish a changed serving tactic, also retain the startup log showing attachment to that exact new store, required M8/M16 entries, no out-of-range/cache-fallback warnings, and a short same-shape GPU trace. Compare the kernel tile/scheduler signatures and GPU timing against the baseline. The generic “cache hit” log is emitted once per operation/runner, so it does not by itself prove every M8/M16 serving call used a particular entry. Cache changes alone never prove a speedup.

A cache snapshot collected now is current evidence; it cannot retroactively prove its bytes were identical during 005. The earlier logs establish the directory and successful preload, not a historical cache SHA.

The primary archive `environment/autotune-evidence-001/managed-cache.tar` has SHA256 `1a7686bdf6a95fe8f708aba52ec0d53c7d084b57a45500639591332c12d3b175`. It contains 48 entries plus the manifest. The current CUTLASS decode choices are:

| M | N | K | Tactic | Tile | Scheduler | Swap A/B |
|---:|---:|---:|---:|---|---|---|
| 8 | 81920 | 5120 | 4 | 128x32x128B | DP | true |
| 16 | 81920 | 5120 | 4 | 128x32x128B | DP | true |
| 8 | 5120 | 40960 | 6 | 128x32x128B | StreamK | true |
| 16 | 5120 | 40960 | 2 | 128x32x64B | StreamK | true |

All four entries record `cuda_graph_profile_replays=1` and `l2_cache_policy=cold`. Here DP names the GEMM tile scheduler, not additional GPUs. Compare cold 014's cache against this report. Stored choices are verified; runtime dispatch changes and speed effects require the serving evidence described above.


## Cold 014 retune and superseded standalone proposal

The standalone `proposal-vllm-cutlass-fresh-autotune.json` was staged before the primary chose cold 014 and is now marked **superseded; do not launch separately**. Its only serving change was cache placement, preserving the exact 005 command:

`VLLM_FLASHINFER_AUTOTUNE_CACHE_DIR=/workspace/ripple-opt/cache/flashinfer-autotune-fresh-candidate`.

For cold 014, the primary should use that run's own fresh cache root and retain its actual paths in the manifest. Do not delete or replace the original cache. Start a new server process under the existing 70,000,000,000-byte guard. No extra background workload or benchmark should overlap startup tuning. Keep model, precision, backend, draft, capture sizes, context, and serving arguments fixed for the control pair.

The shared FP4 GEMM scratch buffer starts at 40 MiB, but the C++ runner can allocate a larger required workspace. Autotuning also synthesizes shape-specific inputs and capture buffers. There is no source-derived total-memory bound below 70 GB; the external guard must cover the entire warmup. Retain the existing startup timeout; stop a guarded failure instead of increasing the memory budget.

After successful warmup: archive the new cache, compare stored choices, run required feature smokes and an unprofiled correct natural schedule. If decode tactics are unchanged and speed is within repeat noise, stop this line of tuning. A promising result still requires the two-request 128K capacity gate and broader matrix. Changing draft precision simultaneously would confound this 005 control; if the parent instead starts from 012, create a separately pinned 012-derived proposal and paired control.

Primary sources:

- [vLLM autotune default](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/kernel.py#L289), [bucket builder and dummy run](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/warmup/kernel_warmup.py#L447), [managed cache warmup](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/warmup/kernel_warmup.py#L649), [cache root selection](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/warmup/flashinfer_autotune_cache.py#L169).
- [FlashInfer CUTLASS runner](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/gemm/gemm_base.py#L3219), [NVFP4 timing configuration](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/gemm/gemm_base.py#L9998), [32-tactic table](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/include/flashinfer/gemm/fp4_gemm_cutlass_template_sm120.h#L187), [untuned fallback](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/csrc/fp4_gemm_cutlass_sm120.cu#L141).
- [Environment metadata](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/autotuner/autotuner.py#L314), [measurement policy](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/autotuner/autotuner.py#L4517), [managed entry publication](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/autotune_cache.py#L432).
