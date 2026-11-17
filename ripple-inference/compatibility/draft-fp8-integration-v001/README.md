# Optional FP8 draft KV-only integration, v001

Status: **source-audited candidate, CPU packaging checks passed; not run on GPU**.
This is an optional experiment after the FP8-draft profile identifies worthwhile
context-projection work. It is not a promoted configuration or a measured speedup.
Only the primary agent may deploy or benchmark it.

The deployment is an isolated vLLM general plugin. It changes the exact Ripple
DFlash2 class in memory in each process; it does not edit the installed vLLM
package or the preserved baseline. The additive `candidate.patch` creates only
`ripple-inference/plugins/draft-fp8-kv-v001/`. Do not apply it to a running process.
`runtime-manifest.json` records every deployed byte. Include the extensionless
`.dist-info/METADATA` and `.dist-info/entry_points.txt` in the run's input snapshot.
`deployment.tar` is a deterministic, byte-preserving transfer archive of only the
nine runtime files, under `draft-fp8-kv-v001/`; its SHA is in the runtime manifest.

## Why this hook and operation

Exact vLLM source: `2deea9af98f5d26334fa98cde44df2db4a09ba72`.
`process_weights_after_loading` in model-loader `utils.py` first processes every
quantization method, then calls `finalize_model_weights`. That function visits
children before parents and invokes model post-load hooks. The inherited Ripple
draft hook builds context buffers. The plugin invokes that original hook first,
then builds, validates and installs a dedicated `_context_kv_proj`, before the
loader returns the model to DFlash setup and subsequent profiling/compilation/
graph capture. It refuses a repeated post-load or `load_weights` call after
installation. Weight-transfer, direct reload, sleep and offload modes are rejected;
this is an immutable serving experiment, not a reload implementation.

The existing FP8 path invokes five full QKV projections for target-context states,
then discards Q. The proposed module concatenates the **already quantized** K/V
rows and their unchanged per-output-channel FP32 scales, in layer order. It uses
the same CUTLASS FP8 kernel class and dynamic per-token activation quantizer. The
original full QKV projections remain intact for draft-query attention. No target
weights, target KV settings, draft-query computations, sampling, verification or
acceptance code are changed. The existing norm, reshape, NoPE restoration and
cache-insertion code remains in use.

| Operation, per context row M | Original FP8 fallback | Candidate |
|---|---:|---:|
| Projection output channels | 5 × 12,288 | 10,240 |
| Projection MACs | 314,572,800 × M | 52,428,800 × M |
| GEMM calls | 5 | 1 |
| Dynamic activation quantizations | 5 | 1 |

That is a sixfold reduction in MACs for this particular operation, not a sixfold
decode improvement. Added persistent buffers total **52,469,760 bytes**:
52,428,800 FP8 weight bytes plus 40,960 scale bytes. Original weights remain loaded.
Measured profile007/008 shares (48.3% target NVFP4 MLP, 24.5% target FP8 projections,
14.8% all BF16 draft GEMMs) do not isolate this operation, and cannot establish its
FP8 candidate's speed limit. Profile017 is the relevant next evidence.

## Guarded first trial

This version requires the exact 14 source-file hashes, exact Ripple DFlash2 class,
five layers, NoPE layer 4, SM120, TP/PP/DP=1, BF16 source activations, processed
online `Fp8PtpcOnlineLinearMethod`, exact CUTLASS FP8 kernel, E4M3FN weights,
column-major `[5120,12288]`, channel scales `[12288,1]`, and no bias/static input
scales/LoRA/offload. Configuration is deliberately bounded to draft width 7
(8-token verification), two sequence slots and 16–2048 prefill rows. Default
baseline016 uses 1024. Wider speculation or larger prefill requires a new reviewed
candidate; it must not bypass a guard silently.

Model/revision and environment locks are external prerequisites, unchanged from
candidate016: RedHat target revision `b23d6f294102d2266a77f166bd0a35574579810b`,
Ricursive draft revision `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`, and the exact
offline wheel/environment lock. Source hashes are not substitutes for checkpoint
hashes or compiled-extension provenance.

## Deployment and command

Copy only `launch.py` and the entire `plugin/` subtree to a new immutable
`/workspace/ripple-opt/plugins/draft-fp8-kv-v001/`. Alternatively, review/apply the
additive patch in the canonical Git repository, then transfer those files. Do not
copy `.venv/`, `.uv-cache/`, tests or local fixtures to the server.

CPU-only preflight against the existing environment, run outside any benchmark:

```bash
CUDA_VISIBLE_DEVICES='' /workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python \
  /workspace/ripple-opt/plugins/draft-fp8-kv-v001/launch.py --preflight-only
```

Expected: all 14 source pins pass, the entry point is unique, `torch_imported` is
false. This command imports no model and does not test the CUDA kernel.

For the actual candidate, preserve candidate016's serving argv and change its
command prefix from `.../bin/vllm` to:

```bash
/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python \
  /workspace/ripple-opt/plugins/draft-fp8-kv-v001/launch.py \
  --reports-dir /workspace/ripple-opt/runs/NEW_RUN/projection-gate -- \
  serve <the complete unchanged candidate016 serving arguments>
```

The report directory must not already exist. Keep API credentials in their
existing secret environment variable; neither launcher nor plugin prints the
environment or adds credentials to argv. Preserve other plugin allowlist entries.
The launcher adds its plugin path to both `sys.path` and inherited `PYTHONPATH`,
and explicitly registers in the parent. vLLM general-plugin discovery repeats
registration in engine/worker processes. Entry-point import is intentionally
stdlib-only; source validation and actual imports run inside the callable, where
vLLM does not catch and ignore exceptions.

Use a new experiment ID and isolate at least `VLLM_CACHE_ROOT` and
`TORCHINDUCTOR_CACHE_DIR` from baseline016. Use a new generated-code cache scope
for this plugin; do not allow an old compiled graph to stand in for the candidate.
Keep existing FlashInfer autotune/artifact caches and all serving/model/precision
flags otherwise identical. Archive the resolved configuration and full inputs
snapshot before launch. Run through the existing **70,000,000,000-byte whole-device
guard**, including startup and validation allocations. Do not raise the limit.

The new process must log `RIPPLE_FP8_KV_V001_INSTALLED` and produce a fresh
`projection-worker-PID.json` with `passed:true` and `derived_bytes:52469760`.
A listening API or a registration-only log is insufficient. A missing report,
failed gate, hash mismatch, memory violation or unexpected fallback rejects the
trial. Do not accept a baseline process that started without installing the plugin.

## Required runtime proof

1. The mandatory startup gate checks the copied FP8 weight bytes and scale values
   exactly; eager reference/candidate output at M=1,2,7,8,16,31,127 and the configured
   prefill bound; zero and outlier patterns at M=8,16 and that bound; CUDA graphs at
   M=8 and16 replayed with two changed inputs; integrated K/V reshape, grouped K
   normalization and distant
   in-range RoPE/NoPE behavior. It preserves global RNG by using a private generator.
   Numeric policy is rtol=atol=1/64 and NRMSE≤1/256. This conservative experimental
   gate allows some BF16 rounding differences; it is **not** a proof of model
   quality, bitwise equivalence or equal sampled outputs. Do not relax it merely
   to pass. Record observed errors and investigate any failure.
2. After normal server warmup, require the actual full draft/target graph captures,
   all existing strict JSON/tool/streaming/reasoning feature probes, correct natural
   reasoning, and two independent near-128K requests with real overlap. The helper
   captures only projection, not the complete serving graph or KV writes; those
   are established by the full server workload. If structured thinking plugin is
   enabled, hold its version fixed in both controls.
3. Profile the same short workload as017 separately from timing. Confirm context
   projection changes from five `[M,5120]×[5120,12288]` calls to one
   `[M,5120]×[5120,10240]`, while full draft-query QKV and target kernels remain.
   Attribute context M≈8/16 versus draft-query M using trace ranges/shapes, not just
   a kernel name. Confirm the new module's source/report, kernel dispatch and no
   dequantized fallback. Record wall-time and GPU duration of the affected region.
4. Run clean, matched benchmark-v3-r2 output-speed groups at C1/C2 and short/32K/
   near-128K contexts. Hold prefix-cache protocol, prompts, seeds, sampling, graph
   sizes and precision fixed. Report reasoning/output TPS and acceptance separately,
   correctness/natural completion, TTFT and memory. The primary comparison is
   candidate016 FP8 draft with versus without this projection. Compare to BF16
   baseline015 separately. Promotion needs an end-to-end improvement, no required
   feature regression and the strict two-context memory/capacity gate.

Rollback is a process restart using preserved baseline command and caches without
this launcher/PYTHONPATH. There are no installed baseline file changes to undo.

## Local validation and regeneration

The local standard-library suite checks Python 3.12 syntax, source-pin failure on
changed/missing bytes, plugin discovery, configuration guards, mocked post-load
ordering/reload rejection and runtime artifact hashes. It does not import torch.
The local host Python is3.15; syntax parsing explicitly targets3.12. No CPU test
claims FP8 math, Torch compilation, CUDA capture or inference correctness.

Use `uv` and the isolated `.venv` under this directory to run `test_cpu.py`.
`build_artifacts.py --source-repo <canonical repo>` reads exact Git blobs at the
upstream commit, emits `source-pins.json`, `runtime-manifest.json`, and the additive
patch. It does not change the source repository. Regenerate hashes/patch after any
reviewed runtime edit, then rerun CPU tests; freeze bytes before deployment.

`candidate-vllm-draft-fp8-projection-001.json` is the prepared trial configuration;
`CONFIG-DIFF.json` proves its serving arguments match candidate016 exactly. Only
the executable prefix and two compilation-cache directories change, in addition
to experiment metadata. Its gate reports live inside `runs/<run_id>/` so normal
run archival preserves them. `prepare_config.py` can regenerate it from the exact
recorded baseline bytes. Renaming the experiment requires updating both its
`run_id` and the report-directory argument together before freezing inputs.

Independent source review is recorded in
`outputs/reviews/resume-review-v001/REPLAY-AND-PROJECTION-REVIEW.md`; it found no
source blocker to a guarded trial. The reviewed runtime patch remains unchanged.

Primary references: [vLLM post-load order](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/model_loader/utils.py#L152),
[model hook traversal](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/model_loader/weight_utils.py#L1492),
[DFlash context projection](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash.py#L691),
[online PTPC](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/quantization/online/fp8.py#L422),
[CUTLASS dispatch](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/scaled_mm/cutlass.py#L153),
[Ripple NoPE](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive_dflash2.py),
[general plugins](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/plugins/__init__.py#L77).
