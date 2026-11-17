# SGLang 003 bounded speed candidates

Both candidates are **source-supported, runtime-unverified**. No engine code, vendor model implementation, checkpoint precision, attention backend, or speculation width changes are proposed. The only local execution was six CPU validation checks. The primary agent owns all deployment and profiling decisions.

Use the archived valid 003 configuration as the control. Its correct natural-schedule result was 55.683 reasoning tokens/s, versus 93.24 in the corresponding vLLM baseline; those prior observations motivate this audit, but the final comparison must use the frozen bench-v3-r2 methodology and matched workload matrix. They do not establish which SGLang operation is limiting speed.

## What 003 already does

The archived server log resolves `enable_torch_compile=False`, `torch_compile_max_bs=32`, full decode CUDA graphs, disabled prefill graphs, and captured request batches 1/2. Target verification and the draft both captured CUDA graphs; the verify width is 8. The selector was folded. Three DFlash helper functions already use `@torch.compile`: grouped convolution, edge scoring, and Viterbi decoding. Turning on the global compile flag therefore adds whole-forward compilation where possible; it does not turn a wholly eager implementation into a compiled one.

Keep these003 settings: target FlashInfer attention, target FP8 KV, draft Triton attention and FP8 KV, 16K draft window, 8 verification tokens, `max_running_requests=3` for an actual two-request workload, chunked prefill 1024, graph batches 1/2, radix cache disabled, and static fraction 0.62. The 70,000,000,000-byte whole-device guard remains mandatory. Lower memory use earns no performance credit.

## First collect one short profile

1. Start unchanged 003 in an isolated run under the existing guard. Warm the known smoke request and confirm successful graph initialization.
2. Start the known correct natural schedule with bench-v3-r2, at concurrency 1. After observing its first reasoning delta, send `profile-request.json` through `profile_api.py start`. It requests 32 forward steps, CPU and GPU activities, shapes, no Python stacks, and no stage split. `num_steps` counts forward steps, not generated tokens. The source automatically stops at its target counter; this small window can include an extra boundary step. Let the original generation finish and retain its correctness result.
3. Retain the Chrome trace, server log, guard telemetry, raw output, and exact inputs. Check that actual GPU kernel events appear; HTTP 200 alone is insufficient. Record any profiler overhead or failure. If the trace only exposes graph launches, mark the kernel breakdown unavailable; do not infer a GEMM percentage from it. A separate graph-aware tracing pass is optional only if time remains.
4. Aggregate GPU time by target NVFP4 MLP GEMM, target FP8 projections, draft BF16 GEMM, attention, quantization, normalization/pointwise, and other work. Also inspect CPU gaps and whether CUDA graphs are being replayed. Check any category ambiguity against dimensions and source; retain unknowns. Do not carry over vLLM's measured kernel percentages to SGLang.

Primary-only example, assuming the bundle is copied to `/workspace/ripple-opt/sglang-speed-candidates` and the API key already exists in the private environment:

```sh
/workspace/ripple-opt/venvs/sglang-0.5.19-cu130/bin/python \
  /workspace/ripple-opt/sglang-speed-candidates/profile_api.py start \
  --output-dir /workspace/ripple-opt/results/SG_PROFILE_RUN/profile
```

`profile_api.py stop` is available if the short request ends before the automatic stop counter. The output directory must identify the actual isolated run. Do not rank the profiled request's TPS; replay without profiling for speed comparisons.

## Two independent candidates

| Candidate | Exact delta from 003 | Why it may help | Evidence and boundary |
|---|---|---|---|
| Full-forward compile | `--enable-torch-compile --torch-compile-max-bs 2` | Fusion and removal of work around existing opaque kernels and graph capture | The full decode runner wraps the model forward in `torch.compile` before capture. Request batch 2 covers 8 and 16 target verification positions at width 8. The vendor model does not opt out through `_can_torch_compile=False`. Tracing this adapter successfully is unverified. |
| NVFP4 cuDNN | `--fp4-gemm-backend flashinfer_cudnn` | A different implementation of the same W4A4 MLP GEMMs | Compressed-tensors NVFP4 dispatch reaches FlashInfer `mm_fp4(... backend="cudnn")`. FlashInfer 0.6.18 explicitly lists SM120 support. Installed frontend 1.31.0 / backend 9.20.0.48 and CUDA 13 exceed its minimum checks. Import, workspace sizing, and actual dispatch must still pass on the node. |

Choose the first trial from the profile: substantial unfused pointwise/quantization or CPU dispatch work supports the compile trial; dominant NVFP4 GEMM time supports cuDNN. CUDA graphs already remove many host launch costs, so global compilation may have limited benefit. If the profile is inconclusive, a single compile-only trial is reasonable, but its expected gain is unknown. Do not combine the two before measuring each independently.

The compile wrapper uses the pinned default mode `max-autotune-no-cudagraphs`; SGLang performs the outer CUDA graph capture. The source does not request `fullgraph=True`, so graph breaks and partial compilation are possible. The limit 2 means request batch size, not the 8/16 target token positions. More compile-time memory, workspaces, or latency are possible. Changed fusion/order can perturb numerical results even though formats and model weights are unchanged; re-run correctness gates.

The cuDNN option affects only the NVFP4 scheme. The mixed checkpoint's FP8 attention projections continue using their original implementation. Both CUTLASS and cuDNN take the same non-TRTLLM swizzled scale route, and activation quantization is unchanged. No W4A16 substitution or SM100-only TRTLLM path is used. This candidate is independent from the failed 004 XQA attention trial.

For either: require model-load coverage, guarded startup, plain/schema/tool/multi-turn smokes, explicit thinking+schema, real DFlash counts, then one unprofiled correct natural schedule. Stop a failed or slower candidate promptly. A promising candidate must pass the two independent 128K capacity test and the final general/code/context matrix before promotion. Record zero retraction evidence using the established conditional source/log audit; do not turn an absent lazy metric into a numeric zero. No measured acceleration claim without a corresponding control.

Do not enable metadata-glue graphs: the exact decode runner explicitly disables that option for the DFlash family because cached host-fed verification plans would be incorrect. Do not switch attention/page layout or test speculative widths in the same trial.

## Reproducible package

`bundle/serve_redhat.py` is an isolated copy of the **historical 003** launcher with only two new option paths. Its default argv matches 003 except for the identical pinned template's new directory. `serve_redhat.baseline003.py` preserves the exact original bytes (SHA256 `72f2c1cbc6aded3fffebb07fc27300995761f43f1955effa58e0c41241abc3cd`). The model, parser, template, and vendor requirements are unchanged, verified against `bundle/source-manifest.json`. The historical input tar is under the primary repo's `environment/historical-inputs/baseline-sglang-dflash-fp8kv-003.tar`.

The two `proposal-*.json` files are full launch proposals using the new wrapper path, not deployed configurations. `local-validation.json` records six passed CPU checks. `source-evidence.json` contains source URLs and byte hashes, including the exact baseline log/config/environment used here. All runtime statuses in this package remain unverified.

Pinned source references:

- [Full graph capture and compile hook](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/runner/decode_cuda_graph_runner.py#L1137), [batch-size filtering](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/runner/base_cuda_graph_runner.py#L96), [model opt-out](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/model_executor/runner/base_runner.py#L463).
- [Compiler mode and wrapper](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/compilation/torch_compile_decoration.py#L43), [already-compiled DFlash helper](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/models/dflash.py#L395).
- [CT NVFP4 weight handling](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/compressed_tensors/schemes/compressed_tensors_w4a4_nvfp4.py#L91), [FP4 dispatch](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/modelopt_quant.py#L133), [backend mapping](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/fp4_utils.py#L125).
- [FlashInfer 0.6.18 cuDNN SM eligibility](https://github.com/flashinfer-ai/flashinfer/blob/v0.6.18/flashinfer/gemm/gemm_base.py#L6079), [minimum library checks](https://github.com/flashinfer-ai/flashinfer/blob/v0.6.18/flashinfer/gemm/gemm_base.py#L2640). The tag URL is accompanied by the downloaded source SHA256 in the evidence manifest; it is not represented as a Git commit pin.
- [Profile request schema](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/io_struct.py#L2110), [profiler implementation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/profiler_manager.py#L125), [HTTP endpoint](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/http_server.py#L1171).
