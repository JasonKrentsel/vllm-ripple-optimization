# SGLang 003 node profile and compile-only follow-up

This package is ready for primary-agent execution when the GPU is free. **No server or GPU was accessed.** Eight CPU staging checks passed. The profile run preserves the exact historical 003 launcher and unmodified vendor files; the follow-up uses the previously audited compile wrapper. Both new runs remain runtime-unverified.

`profile-sglang-dflash-node-001.json` changes only the equivalent launcher/template directory, profiler environment, and diagnostic lifetime bounds. Target FlashInfer attention, CUTLASS NVFP4, FP8 projections and target KV, Triton draft attention, FP8 draft KV, 16K draft window, 8-token verification width, graph batches 1/2, chunk 1024, full-token cap 262400, and max-running 3 remain as in 003. Startup is bounded to 900 seconds and the guarded run to 1800 seconds. The 70,000,000,000-byte whole-device guard remains active.

The profile enables scheduler/operation NVTX and pins `SGLANG_PROFILE_V2=0`, matching the inspected legacy profiler path. It disables optional startup graph-capture tracing to avoid a second profiler. `SGLANG_TORCH_PROFILER_DIR` points inside the owned run, but the **Nsight report is written under `/workspace/ripple-opt/profiles`**, not that directory. Do not add vLLM's `--profiler-config` to SGLang or activate PyTorch CPU/GPU profiling alongside Nsight.

## Exact workload and launch

Copy the whole package to `/workspace/ripple-opt/sglang-profile-001`, and copy the profile configuration byte-for-byte to `/workspace/ripple-opt/profile-sglang-dflash-node-001.json`. Keep the existing `launch_profile.py`, `serve_guarded.py`, `stop_run.py`, `run_authenticated.py`, `profile-tools`, and frozen `bench-v2` files at their recorded paths. Include this package and those helper hashes in the primary input manifest. `source-evidence.json` records the expected local bytes.

The prepared file is byte-identical to the file used for vLLM's node 008 profile (SHA256 `c775aea4a76027f82e3a2dc70f59718e3781ae6f0a838a6de834cb6e556a32df`). The selected group is `reasoning_v2_schedule_6jobs-short-c1-r0`: 268 prompt tokens and a 16384-token natural output cap. The 003 and 005 selected messages and cap compare equal. The controller retains the original temperature 0 and payload settings, with continuous usage; it does not add a seed, padding, forced generation length, or schema.

`invocations.json` provides exact argv arrays. Before launch, replace `SOURCE_GIT_COMMIT` with the full primary repository commit containing this package. The launcher validates that commit's syntax and records it; it cannot establish the working tree was clean, so the primary must commit/hash the inputs first.

```sh
/workspace/ripple-opt/venvs/sglang-0.5.19-cu130/bin/python \
  /workspace/ripple-opt/launch_profile.py \
  /workspace/ripple-opt/profile-sglang-dflash-node-001.json \
  --granularity node --source-commit "$SOURCE_GIT_COMMIT"
```

After the existing guard reports readiness and the server log confirms target/draft graph capture, run:

```sh
/workspace/ripple-opt/venvs/sglang-0.5.19-cu130/bin/python \
  /workspace/ripple-opt/run_authenticated.py \
  /workspace/ripple-opt/venvs/sglang-0.5.19-cu130/bin/python \
  /workspace/ripple-opt/profile-tools/profile_workload.py \
  --engine sglang --base-url http://127.0.0.1:31000 \
  --model ripple-redhat-sglang-candidate --api-key-env VLLM_API_KEY \
  --bench-dir /workspace/ripple-opt/bench-v2 \
  --prepared /workspace/ripple-opt/sglang-profile-001/prepared-cases.json \
  --case-id reasoning_v2_schedule_6jobs-short-c1-r0 \
  --granularity node --trigger-timeout 300 --generation-timeout 900 --control-timeout 15 \
  --output /workspace/ripple-opt/runs/profile-sglang-dflash-node-001/profile-control
```

No key is placed in argv. The wrapper uses the existing private key; no separate admin key is configured. The controller is unchanged from node 008 (SHA256 `0d55fc12d6998d4cca7652429647d3bd9bf61248fb1e455b7a45ce54b3b3a1dc`). It waits for 512 cumulative output tokens while reasoning is still streaming, then requests `activities:["CUDA_PROFILER"], num_steps:16, profile_by_stage:false`. Its cleanup always attempts stop after an attempted start.

## Capture semantics and traps

- `CUDA_PROFILER` calls `cudaProfilerStart/Stop` in the scheduler process on the base GPU. The pinned SGLang engine already sets multiprocessing to `spawn`; no vLLM process-method override is required. The outer Nsight launcher traces CUDA/NVTX with `--cuda-graph-trace=node`, `--capture-range=cudaProfilerApi`, and `--capture-range-end=stop`.
- Keep `profile_by_stage:false`: the legacy stage splitter handles ordinary prefill/decode but rejects other modes; DFlash uses `TARGET_VERIFY`. Keep `start_step` omitted because it is an absolute scheduler counter. `num_steps=16` is a requested forward-counter window, not 16 tokens or 16 layer calls. The no-start-step branch uses `current_forward_count + num_steps + 1`, so do not assert exactly 16 verification rounds without inspecting the trace.
- `activities:["CUDA_PROFILER"]` deliberately creates no Torch CUDA profiler. `with_stack`/`record_shapes` are false and do not supply Nsight tensor shapes. Shapes are inferred from the verified configuration, kernels, and request concurrency. No memory-history profiling is requested.
- HTTP 200 and the SGLang “profiling done” log do not prove a useful Nsight report. The client can lag server execution; 512 is a client-observed trigger, not an exact token-position boundary. Verify capture occurred during reasoning, before final output, and contains GPU child-kernel events, not merely graph launches.
- Original 003 captured target and draft full graphs for request batches 1/2, width8. This concurrency-one trace should exercise the batch 1/8-position path. It does not prove performance for batch 2/16 positions or long-context attention. NVTX operation ranges captured during startup may not appear around individual graph nodes at replay; their absence alone is not a graph-fallback diagnosis.
- Nsight may add overhead and memory. Keep the guard throughout; a trace run exceeding the ceiling is invalid. Never put profiled response timing into the output-speed ranking.

The outer launcher uses `--kill=none --wait=all`, leaving the guard in ownership after the capture stops. Let generation finish, retain raw output and evaluate the schedule with the existing `reasoning-cases-v2/oracle.py`, then stop only this owned run:

```sh
/workspace/ripple-opt/venvs/sglang-0.5.19-cu130/bin/python \
  /workspace/ripple-opt/stop_run.py profile-sglang-dflash-node-001
```

Wait for the Nsight process to finalize and verify the `.nsys-rep` before reading/exporting it. Check same-process guard coverage, actual graph-node kernels, CUDA API start/stop timestamps, a bounded capture window, normal request completion and oracle result. The controller itself does not run the semantic oracle. Aggregate kernel time into target NVFP4 GEMM, target FP8 projections, draft BF16 GEMM, attention, quantization/normalization/pointwise, and unknowns; inspect host gaps separately. Do not copy vLLM's percentages onto SGLang.

## One compile-only follow-up

`candidate-sglang-torch-compile-001.json` adds exactly `--enable-torch-compile --torch-compile-max-bs 2` to 003's resolved engine argv. Copy it to the recorded root-level path and launch directly through `serve_guarded.py`, **outside Nsight**. Its byte-identical previously audited wrapper SHA256 is `472cb8f5b4071a969108e07806a7b2d047b998edcf5efa57281a993acd8b3d91`. The default CUTLASS backend remains unchanged; the wrapper's unused cuDNN option is not selected. No page change is included.

The flag compiles full forward passes before existing full CUDA-graph capture. The 2 limit counts requests, covering target 8/16-position verification shapes. Three DFlash helpers were already compiled in 003; this trial targets remaining fusion/dispatch. The vendor has no compile opt-out. Partial compilation and graph breaks are possible; source eligibility is not runtime success.

Bounded proof protocol:

1. Use the trace to justify the trial: material pointwise/normalization/quantization work or host overhead provides a plausible target. If opaque GEMMs dominate with little surrounding work, expect limited compile benefit and prioritize the final matrix.
2. Under the existing guard, require successful load coverage, `enable_torch_compile=True`, no compile-disable/error fallback, and successful target/draft batch 1/2 captures. Record startup time and peak. A flag alone proves an attempt, not new fusion; inspect generated-kernel names or a later brief trace if the gain needs explanation. Do not extend into a model port if capture fails.
3. Run the current frozen feature smokes, including ordinary JSON schema, tools, streaming, retained reasoning and explicit reasoning+schema. Require real accepted draft tokens and normal completions. Then replay one unprofiled correct natural schedule with unchanged payload/cap; compare using the current strict cumulative-output accounting. A cap or semantic failure is not a speed win.
4. Stop a failed or clearly slower trial. If promising, repeat the matched unprofiled control/candidate case, then two independent near 128K requests and the final bench-v3-r2 general/reasoning/code/context matrix. Keep missing SGLang retraction metrics distinct from numeric zero and use the established conditional source/log audit.

Do not enable metadata-glue graphs: the exact DFlash runner disables them because host-fed verification plans must be rebuilt each replay. No GPU run, runtime improvement, or engine winner is claimed by this package.

Pinned source references:

- [Profiler configure/counter semantics](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/profiler_manager.py#L125), [CUDA profiler start](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/profiler_manager.py#L273), [stop and stage predicates](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/profiler_manager.py#L386).
- [Spawn initialization](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/engine.py#L1747), [profiling env defaults](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/environ.py#L433), [compile/capture hook](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/runner/decode_cuda_graph_runner.py#L1137), [DFlash metadata-glue exclusion](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/runner/decode_cuda_graph_runner.py#L465).
