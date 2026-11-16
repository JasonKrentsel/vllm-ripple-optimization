# Short profiling plan for Ripple on SM120

**Goal: explain measured output tokens/second and choose the next bounded optimization.** Timing results come from unprofiled runs. Profile one warmed, steady reasoning/decode interval at concurrency1, then a separate concurrency2 interval. Preserve graphs, model pins, draft width, cache settings and the70,000,000,000-byte guard. This research task ran no profiler or GPU operation.

Pins: vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`; SGLang `0bcd822377da7b5718e674eaf9c870d349424dd1`; reported remote Nsight Systems2026.1.0.0. The archived [NVIDIA2026.1 guide](https://archive.docs.nvidia.com/nsight-systems/2026.1/UserGuide/index.html) was downloaded and inspected. Its graph option documents only `graph` and `node`; do not copy newer `nvtx-precapture` modifiers from current documentation without checking installed help.

## 1. Two bounded captures, with graphs enabled

The primary should wrap a separate, recorded launch of the selected configuration in Nsight. **Put Nsight outside the existing memory guard:** `nsys profile ... python serve_guarded.py PROFILE_CONFIG.json`. Keep `PROFILE_CONFIG.command` as the actual engine command, so the guard owns the real server PID/group. Do not put Nsight inside `cfg.command`: that makes guard liveness depend on a profiler wrapper that can exit while the GPU server survives. This captures the guard's server/worker descendants, not merely an HTTP benchmark client. Warm compilation, graphs and autotune before requesting capture. Start capture after prefill finishes and a natural reasoning stream is advancing. Capture64 engine steps for the first view; use16–32 for the more intrusive kernel view. Steps are engine iterations, not output tokens.

Launch template; use the existing guard interpreter and a new recorded profile configuration. Redirect outer stdout/stderr to a durable log file, not a pipe owned by a short-lived parent:

```bash
nsys profile --trace=cuda,nvtx \
  --sample=none --cpuctxsw=none \
  --cuda-graph-trace=graph \
  --capture-range=cudaProfilerApi \
  --capture-range-end=stop --kill=none --wait=all \
  --output=/workspace/ripple-opt/profiles/UNIQUE-RUN-ID \
  EXISTING_GUARD_PYTHON /workspace/ripple-opt/serve_guarded.py \
  /workspace/ripple-opt/PROFILE-RUN-ID.json
```

The first capture exposes graph launches, CUDA APIs, copies and idle gaps at lower overhead. A second launch/capture changes only `--cuda-graph-trace=node` to expose kernels inside graphs. Disable CPU sampling/context-switch tracing initially; add a short `osrt`/CPU diagnostic only if unexplained host gaps justify it. Do not enable memory tracing, stack capture, shape capture or a second CUPTI profiler simultaneously for this first pass. Nsight itself consumes resources; retain its peak memory separately from the uninstrumented baseline.

`stop` ends collection without shutting down the Nsight session; `--wait=all` waits for the target and re-parented descendants. End this dedicated profile run through the existing `stop_run.py PROFILE-RUN-ID`, which validates and signals the actual guard; allow Nsight to finish exporting afterward. Sampling remains active before, during and after capture until owned server teardown. Even an unexpected Nsight exit must not terminate sampling merely because the profiler PID ended. The outer-wrapper layout provides that separation; see `PROFILING-LIFECYCLE.md`. Check `nsys profile --help` against these switches before launch. The [pinned vLLM guide](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/docs/contributing/profiling.md#L231) recommends `VLLM_WORKER_MULTIPROC_METHOD=spawn`. Preserve or record that setting. If worker traces are absent, diagnose process-tree capture first; `--trace-fork-before-exec=true` is an engine-doc workaround, but NVIDIA notes that tracing the fork-before-exec interval can cause crashes/deadlocks. Do not interpret a client-only trace as an empty GPU workload.

## 2. Exact engine controls and endpoint authentication

### vLLM

Add `--profiler-config '{"profiler":"cuda"}'` to the profile-only launch. The installed `serve-help.txt` confirms `--profiler-config` accepts JSON. [`CudaProfilerWrapper`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/profiler/wrapper.py#L682) calls CUDA profiler start/stop and supplies NVTX iteration ranges. During the warmed request, POST this body to the existing private loopback `/start_profile`:

```json
{"profile_prefix":"reasoning-c1","delay_iterations":0,"max_iterations":64}
```

[`WorkerProfiler.step`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/profiler/wrapper.py#L131) automatically stops collection after the bounded iteration count. A cleanup `/stop_profile` is still appropriate if the request ends before the bound; preserve its response and capture logs. The worker emits `execute_context_..._generation_...` ranges through [`annotate_profile`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu_worker.py#L1377), so select generation-only interior iterations.

The [profile routes](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/profile/api_router.py#L37) attach only when profiling is enabled. **They bypass the normal `--api-key` protection**: the [authentication middleware](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/middleware/authenticate.py#L10) guards `/v1`, `/v2`, `/inference`, `/cohere`, not `/start_profile` or `/stop_profile`. Use only the already-private127.0.0.1 listener and a local control client; expose no new route/proxy and enable no dev-mode collective-RPC endpoint. Sending a bearer token does not repair that route's missing enforcement.

Do not rely on `--enable-layerwise-nvtx-tracing`: its [exact definition](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/observability.py#L88) says it is deprecated, no longer traces individual layers, and does not work with graphs. Optional `--cudagraph-metrics` reports dispatch/padding frequencies; it is useful for checking replay coverage, not a replacement for the trace.

### SGLang

No Torch-profiler launch option is required for CUDA API gating. POST to the private loopback `/start_profile` while the warmed generation is already running:

```json
{"activities":["CUDA_PROFILER"],"num_steps":64,"with_stack":false,"record_shapes":false,"profile_by_stage":false,"profile_prefix":"reasoning-c1"}
```

The exact [`SchedulerProfilerMixin`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/profiler_manager.py#L273) invokes `cudaProfilerStart/Stop`; `num_steps` bounds collection. This audit covers the default `SGLANG_PROFILE_V2=false` path; record the actual environment. Omit `start_step`: [its implementation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/profiler_manager.py#L141) uses an absolute forward counter, clamped to current+1, so `start_step:3` does not mean skip three more steps after warmup. Stop explicitly if the workload ends early. Use a separate control request/thread, leaving the generation request active.

SGLang marks [both profiling routes](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/http_server.py#L1171) `ADMIN_OPTIONAL`. Its [auth decision](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/utils/auth.py#L135) requires the admin key when configured, otherwise the normal API key when configured; neither key means no protection. Reuse the private credential-reading client, without putting secrets in command lines or artifacts. The pinned docs' layerwise example disables graphs; do not adopt that change for the primary trace. Profiling only an independently launched HTTP client also cannot capture this server's kernels.

## 3. Attribute work and produce a small decision table

Keep graph launch IDs, correlated CUDA APIs and GPU timeline intervals. Report target verify, draft forward+selector, identifiable selector/sampling kernels, copies, and GPU-idle gaps. Compute device-busy time from the **union** of GPU intervals; summing concurrent kernel durations can exceed wall time. A long CUDA API call is host duration, not necessarily GPU execution. CPU-gap causes remain hypotheses until correlated with scheduler/CPU evidence.

The exact vLLM [DFlash2 `_generate_draft`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash2/speculator.py#L214) runs the draft model, prepares candidates, then samples. Recognizable Triton kernels include `_selector_walk_kernel` and `_cache_draft_logits_kernel`; some selector matrix operations share generic GEMM names. In SGLang, [`forward_batch_generation`](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/dflash_worker_v2.py#L2006) can fold selector/sampling into the draft graph, then calls the target verify path at line2093. Confirm the graph-folded startup log and actual replay. Do not misclassify the folded tail as zero selector cost.

If a graph's generic GEMMs cannot be reliably split into draft versus selector, report that component combined and name the unidentified share. No existing verified flag in these pins promises a perfect three-way graph attribution. A separate, bounded eager diagnostic can fingerprint ambiguous kernel sequences, but its timing cannot represent the graph-enabled configuration. Any added instrumentation must be versioned and profiled separately; do not claim source-level phase names establish measured attribution by themselves.

Extract `nsys stats` kernel/API summaries (check available report names locally), save the `.nsys-rep`, and retain a short table: phase, summed kernel time, non-overlapping wall span, iterations, accepted/output tokens, graph replay count, idle-gap fraction, peak memory. Compare equivalent workload/context intervals. If NVFP4 GEMMs dominate, test B12x dispatch; if attention dominates, test the supported attention backend; if draft/selector dominates, sweep effective draft width; if the GPU waits for host launches, inspect graph coverage and scheduling before kernel development. Confirm every winning hypothesis in unprofiled output-t/s runs.

## 4. B12x options verified against the exact vLLM API

These are built-in backend choices, not a request to install arbitrary kernel plugins. The installed help and [`arg_utils.py`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/engine/arg_utils.py#L1947) expose `--kernel-config`. Use one isolated override, merging it with any existing kernel configuration:

```text
--kernel-config '{"linear_backend_per_quant":{"nvfp4_w4a4":"flashinfer_b12x"}}'
```

For the second, separate candidate replace only `flashinfer_b12x` with `b12x`. The [backend map and per-quant precedence](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/kernels/linear/__init__.py#L276) confirm both names. Keep FP8 attention projections and W4A4 activation semantics unchanged. Require the applied-override log and selected kernel-class log, then runtime kernel evidence; a flag's acceptance is insufficient.

`flashinfer_b12x` requires SM12x and [`has_flashinfer_b12x_gemm`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/flashinfer.py#L807), which checks FlashInfer CuteDSL and either `Sm120B12xBlockScaledDenseGemmKernel` or the older `Sm120BlockScaledDenseGemmKernel` symbol. Native `b12x` requires the bundled Python `b12x` package, specifically [`b12x.gemm.blockscaled` and `b12x._lib.intrinsics`](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/utils/b12x.py#L25), plus the implementation's `is_supported()` gate; it ultimately calls `blockscaled.mm_nvfp4`. Installed FlashInfer0.7.4 clears the source's version threshold but does not prove those imports/gates pass. Record feature detection in the candidate environment. SGLang0.5.19 exposes no B12x FP4 backend choice; do not invent a flag or silently change its dependencies.

Source snapshots and SHA256 hashes: `profiling-source-manifest.json`. Related dispatch details: `THROUGHPUT-KNOBS.md`.
