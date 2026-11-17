# Ripple DFlash2 speed knobs in pinned vLLM

Source audit only; no GPU tests or configuration changes were performed here. Engine: vLLM `0.34.0rc1.dev643+g2deea9af9`, commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`. Draft: `ricursiveAI/Ripple-65B-Preview-DFlash2`, revision `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`. Preserve baseline004 and the 70,000,000,000-byte limit. Rank passing configurations by output TPS, including natural reasoning-block TPS; memory savings have no independent value.

## Configuration verdict

| Knob | Exact configuration / interpretation | Source verdict and limits |
|---|---|---|
| Four-token verification block | `num_speculative_tokens: 3` | Three proposed draft tokens plus the anchor/bonus query. Configurable in the existing implementation; runtime untested here. |
| Eight-token verification block | `num_speculative_tokens: 7` | Current measured baseline. |
| Sixteen-token verification block | `num_speculative_tokens: 15` | Matches checkpoint block size 16, including anchor. Configurable; runtime untested here. Needs graph budget at least 32 tokens for concurrency two. |
| Draft BF16 KV | `kv_cache_dtype: "bfloat16"` inside `--speculative-config` | Existing baseline. Keep target `--kv-cache-dtype fp8_e4m3`. Draft weights remain BF16. |
| Draft FP8 KV | `kv_cache_dtype: "fp8_e4m3"` inside `--speculative-config` | Supported independent cache override. Use draft `attention_backend: "FLASHINFER"` or a separately tested `"TRITON_ATTN"`. FP8 draft runtime still requires qualification. |
| Draft backend | `attention_backend` inside `--speculative-config` | Independent of target backend. Baseline logs show draft `FLASH_ATTN`, FlashAttention version 2; target `FLASHINFER`. |
| Rolling 16K draft history | No native equivalent found to SGLang `--speculative-draft-window-size 16384` | vLLM preserves four native 4096-window layers and the fifth full-attention NoPE layer. Do not claim engine window parity. |
| Draft maximum sequence length | `max_model_len` inside `--speculative-config` | A sequence-length limit, **not** a rolling context window. Do not set 16384 as a substitute: it can constrain supported long sequences/speculation and does not implement last-16K attention. |
| Draft sampling | `draft_sample_method: "greedy"` (default), or `"probabilistic"` | Probabilistic mode is a later optional experiment; DFlash2 has a code path that stores draft logits and samples its candidate distribution. Additional GPU memory and sampling work require measurement. Keep standard rejection. |

The [checkpoint config](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/config.json) declares block size 16, five layers, four sliding-attention layers with window 4096, a full-attention NoPE layer, and `is_causal:false`. Its [author model card](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/README.md) describes that architecture. This is the trained block size; it is not evidence that every configured width has equal acceptance or speed.

vLLM's [DFlash2 configuration class](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash2/config.py) inherits DFlash. The [draft grouped-convolution constructor](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/qwen3_dflash2.py#L253) sets its actual block width to `1 + num_speculative_tokens`. The [speculator](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/speculator.py#L67) uses the same query count. No equality-to-16 guard exists in this DFlash2 path. Widths 4/8/16 are therefore bounded configuration experiments, not a model port. Do not accidentally set `num_speculative_tokens:16`, which requests a 17-query block. Do not extrapolate beyond the trained block in the initial sweep.

## FP8 changes backend dispatch

The [speculative config fields](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/speculative.py#L548) and [DFlash loader](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/worker/gpu/spec_decode/dflash/utils.py#L29) independently override draft backend and cache dtype. Omitting the draft cache dtype inherits the FP8 target setting; keep it explicit in every immutable experiment.

On SM120, the pinned [FlashAttention dtype gate](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/backends/fa_utils.py#L213) accepts FP8 only for supported SM90/SM100 combinations, **not SM120**. Its default version selection falls back to FA2 on SM120. Thus forcing `FLASH_ATTN` with FP8 draft KV is not a valid recommendation for this pinned build.

[FlashInfer](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/backends/flashinfer.py#L631) advertises FP8, sliding-window and noncausal support. Its [graph capability logic](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/backends/flashinfer.py#L1307) explicitly recognizes SM12x as an XQA architecture; noncausal uniform-batch graph support depends on that dispatch and the kernel capability checks. This is source-supported eligibility, not proof the candidate executes the fastest path. Save actual selected backend, kernel/graph logs, errors and memory. Do not force an SM100-only TRTLLM backend based on the word Blackwell. [Triton attention](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/attention/backends/triton_attn.py#L326) is another advertised FP8/noncausal backend, but its speed must be measured.

The draft checkpoint has BF16 weights and no supplied calibrated KV-scale scheme. The [attention layer's unquantized weight-loading path](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/attention/attention.py#L631) resets default scales to 1.0; [scale initialization](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/layers/attention/attention.py#L159) confirms those values. Report scale source explicitly rather than calling this calibrated FP8. Lower precision can reduce draft accuracy/acceptance and can change the useful width. It does not quantize new model weights. Under correctly functioning standard target verification, changing draft quality is meant to affect proposals/acceptance, not replace target decisions; retain correctness probes rather than claiming bitwise parity across kernels or request scheduling.

## Graph sizing is part of each width experiment

Baseline004 resolves `max_cudagraph_capture_size:16` and decode request sizes `[1,2]`. The pinned [graph shape helper](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/compilation.py#L54) requires `requests × query_width <= recorded_max`; its next helper caps decode graphs at `max_cudagraph_capture_size`. Width16 at concurrency two needs 32 query tokens. Merely changing the draft width would omit this graph and confound the comparison.

For the width16 candidate, replace compilation JSON with at least:

```json
{"cudagraph_capture_sizes":[1,2,8,16,32],"decode_cudagraph_capture_request_sizes":[1,2]}
```

Verify the resolved recorded max is >=32 and that both `(1,16)` and `(2,16)` graph shapes are captured. Width4 and width8 fit within the existing max16. Any extra graph pool counts toward the 70 GB ceiling. DFlash uses full decode graphs when its backend advertises sufficient support; otherwise it falls back to eager execution, and piecewise graphs alone do not cover its draft path. Record that transition rather than interpreting a backend regression as an FP8 arithmetic result.

## Recommended bounded sequence

1. Preserve baseline004: width8, BF16 draft KV, automatic backend resolved to FA2. Establish matched speculation-off output-TPS control and natural reasoning-block tests first.
2. Change only width to4; retain existing graph coverage. Compare c1/c2 output TPS and acceptance by context. Smaller blocks may win where acceptance is low or draft work dominates.
3. Change width to16 with the required graph max32. Requalify peak memory and two128K capacity; compare accepted drafts per verification and actual output TPS. Larger blocks may win with sustained acceptance, but rejected suffix work can erase gains.
4. At a selected width, compare BF16+explicit `FLASHINFER` to FP8+explicit `FLASHINFER`. The BF16 bridge separates cache precision effects from switching away from baseline FA2. Use Triton only as its own measured backend candidate, not an invisible fallback.
5. Only after those results, consider `draft_sample_method:"probabilistic"` at the best width/backend, retaining `rejection_sample_method:"standard"`. It may improve stochastic-task acceptance, but has an extra logits-cache/sampling cost. Leave `enable_adaptive_verification` off: the pinned public config documents it as DSpark-only. Do not use synthetic acceptance or lossy FLy to satisfy the real-speed requirement.

Each candidate keeps the exact target/draft checkpoint bytes, target FP8 KV, 131072 total context, two supported concurrent requests, and feature probes. Start with the frozen short/natural-reasoning workloads, then the selected long-context cases; revalidate capacity/memory when graph/cache allocations change. Report raw proposed/accepted denominators, observed graph execution, phase boundaries, termination/truncation, and quality. Do not call lower allocated memory an optimization win by itself.

Example FP8 draft config (width8; target flags remain unchanged):

```json
{"method":"dflash","model":"/workspace/models/ricursiveAI/Ripple-65B-Preview-DFlash2","num_speculative_tokens":7,"kv_cache_dtype":"fp8_e4m3","attention_backend":"FLASHINFER","draft_sample_method":"greedy","rejection_sample_method":"standard"}
```

The SGLang comparison remains its independently configured width8, FP8 draft cache and 16K compact history. vLLM's full NoPE draft layer can read beyond16K. This difference belongs in the experiment record; it does not justify relabeling a maximum-sequence-length limit as a shared rolling-window setting. vLLM's hybrid cache allocation also differs, so do not reuse the earlier SGLang all-five-layers full-pool memory-savings estimate for vLLM.

## Speculation-off controls require separate launches

No supported per-request speculation-off field or runtime algorithm toggle was found for the exact deployed OpenAI serving paths. Do not send an invented request field and interpret an accepted response as proof it took effect.

* **vLLM:** pinned `ChatCompletionRequest` and [SamplingParams](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/sampling_params.py) have no speculation-disable field. `extra_args` explicitly says it is unused by in-tree sampling implementations. The [scheduler](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/sched/scheduler.py#L298) initializes its speculation token count from engine configuration. The [API router registry](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/launchers/api_server/routers.py) and [normal serving routes](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/__init__.py) expose no documented runtime speculation toggle. Developer collective RPC is not an established safe reconfiguration operation for initialized draft workers/caches/graphs.
* **SGLang 0.5.19:** OpenAI chat, sampling and native generation request structures have no speculation-enable/disable field. Its [`/set_internal_state` implementation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler.py#L4822) only allows `pp_max_micro_batch_size`, `speculative_accept_threshold_single`, `speculative_accept_threshold_acc`, `dspark_force_budget_frac`, and `dspark_clear_info_records`. That whitelist does not allow changing the speculative algorithm or switching the draft worker off.

For a clean matched control, create a new immutable launch without vLLM's `--speculative-config`, or without SGLang's speculative algorithm/draft arguments, and restart the engine after GPU ownership is clear. Preserve the selected target configuration, request fixtures and generation settings. Validate graph selection, whole-device memory and actual absence of draft work in that new process. No-spec may allocate a different KV/graph pool, so a launch flag alone does not inherit an earlier memory qualification.

Changing acceptance thresholds does not stop draft computation. Setting `max_tokens:1` changes the workload. A vLLM `prefill_context_kv_only` launch continues draft-context storage and hidden-state work and is not a clean target-only decode control. A static batch-size speculation schedule is also not a per-request runtime toggle. None of these should stand in for the matched no-spec experiment.
