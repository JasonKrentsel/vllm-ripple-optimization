# DFlash width controls at the installed vLLM pin

Source-only finding at `2deea9af98f5d26334fa98cde44df2db4a09ba72`. No new GPU validation.

**A fixed FP8-draft width-15 trial is the smallest useful follow-up. Confidence-adaptive verification cannot use the current SM120 FlashInfer backend.** The installed source contains more functionality than the speculative-config docstring suggests, but that does not make it compatible with this hardware/backend combination.

| Control | Exact source behavior | Relevance here |
|---|---|---|
| `num_speculative_tokens:15` | Startup configuration sets draft buffer widths and DFlash queries/request to 16. | New frozen server launch; C1/C2 target and draft captures need coverage for 16/32 rows. No per-request HTTP width setting was found in chat protocol or sampling parameters. |
| `num_speculative_tokens_per_batch_size` | Startup-defined inclusive batch-size schedule selects the future draft budget by scheduled request count. The runner masks and publishes only the selected draft prefix. | Potential later C1/C2 policy, not reasoning/content adaptation. DFlash still generates its configured maximum query width for every nonzero budget, so shrinking verification does not remove corresponding draft computation. |
| `enable_adaptive_verification:true` | DFlash2 has an online acceptance estimator and confidence-based target-budget path. Requires full graphs and backend support for GPU-trimmed query lengths; rejects LoRA/PP. | Current FlashInfer reports device/CPU query-length mismatch support only for SM100-family trtllm-gen conditions. It explicitly returns false on SM120; the adaptive manager rejects this backend. Do not enable and assume compatibility. |

The config field's “currently only supported for dspark” docstring is stale relative to executable DFlash2 code. Conversely, the presence of a DFlash2 estimator is insufficient to claim the current deployment supports adaptive verification.

Source anchors (all under `vllm/`):

- `config/speculative.py:614` defines the batch-size schedule; `:678` contains the stale adaptive docstring.
- `v1/worker/gpu/spec_decode/dflash/speculator.py:67` fixes `num_query_per_req=1+num_speculative_steps`; `:175` captures that draft query width; `:517–635` only special-cases a zero budget, otherwise retaining full query width.
- `v1/core/sched/scheduler.py:324` builds the schedule and `:1734` selects the count by scheduled batch size. `v1/worker/gpu/model_runner.py:2428` masks unused draft positions and `:2440` publishes the selected prefix.
- `v1/worker/gpu/spec_decode/dflash2/speculator.py:243` predicts acceptance when enabled; parent `speculator.py:318` constructs the online estimator.
- `config/vllm.py:3425` requires appropriate full-graph capture and rejects LoRA/PP. `v1/worker/gpu/spec_decode/adaptive_verification.py:589` rejects unsupported query-length and variable-graph behavior.
- `v1/attention/backends/flashinfer.py:683` explicitly rejects device/CPU query-length mismatch outside SM100 family; `:1356` further limits variable-query graphs.

## Bounded experiment

Preserve the width-7 FP8 control and use a new width-15 run, with only the speculative maximum and graph coverage required by that change altered. Keep target weights, KV precision, prefix-cache protocol, sampler, prompts, output caps, plugins, FP8 draft quantization, prefill chunk and memory guard fixed. This should precede any combined KV-projection candidate, whose reviewed v001 guard requires width 7.

First prove startup/capture, the standard feature probes, a correct natural scheduling case and the memory limit. Then run the same prepared `general-short-c1`, `general-short-c2` and `reasoning-short-c1` groups under the same cold policy. Capture actual output/reasoning TPS, first-token latency, natural correctness, accepted/proposed/verified tokens, acceptance length, speculative steps and whole-device peak. One observed high aggregate acceptance rate at width 7 does not predict acceptance at positions 8–15: a wider proposal changes the selector's work and draft distribution as well as target verification cost.

If width 15 improves general output speed while preserving reasoning and required features, repeat the winning matched groups and run the full two-near-128K capacity/quality gates before promotion. A batch-size schedule such as C1=15/C2=7 is a separate later trial only if the static-width measurements justify it; it keeps the max-width draft work and needs its own actual graph/throughput validation. The older BF16 width-15 math tie is relevant historical evidence, not a verdict on FP8 general workloads.
