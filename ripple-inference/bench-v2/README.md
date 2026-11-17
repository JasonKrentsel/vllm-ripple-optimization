# Harness v2: engine-aware metrics and conservative memory evidence

Prepared November 16, 2026. New code lives only in `work/bench-v2/` and `work/long-quality-v2/`. The active `work/bench/`, original quality probe, repository copy, and running 004 experiment were not changed. Both engines should use the new version for future matched comparisons; historical runs retain their original manifests and definitions.

## Entry points and layout

Keep `bench-v2/` and `long-quality-v2/` as sibling directories when uploading. The new quality probe explicitly imports `bench-v2`. Existing tasks and prepared quality fixtures are unchanged and can be reused byte-for-byte.

```bash
python bench-v2/ripple_bench.py smoke --engine sglang \
  --base-url http://127.0.0.1:8001 --model ripple \
  --api-key-env VLLM_API_KEY --output NEW-SMOKE-DIRECTORY

python bench-v2/ripple_bench.py bench --engine vllm \
  --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --tokenizer EXISTING-LOCAL-TOKENIZER \
  --tasks-file bench-expanded/tasks.json --split tuning \
  --max-tokens 4096 --concurrency 1 --output NEW-BENCH-DIRECTORY

python long-quality-v2/probe.py run --engine sglang \
  --fixtures PREPARED/fixtures.json --tokenizer EXISTING-LOCAL-TOKENIZER \
  --split tuning --concurrency 2 --structured \
  --base-url http://127.0.0.1:8001 --model ripple \
  --api-key-env VLLM_API_KEY --output NEW-QUALITY-DIRECTORY
```

These commands target existing servers; no server lifecycle operation is included. Use actual ports, model aliases, paths, and secret-variable names from the primary's inventory. `--engine` defaults to `vllm`. The new SGLang flag adds `return_spec_tokens_details:true`; all workload text, sampling, output caps, tool definitions, and schema requests remain unchanged. Pinned SGLang source confirms `ignore_eos` and `min_tokens` are valid OpenAI request fields, so capacity controls require no translation. The quality probe retains explicit `clear_thinking:false` and truncation-as-inconclusive behavior.

## Speculative metrics

The implementation follows the pinned SGLang 0.5.19 audit at commit `0bcd822377da7b5718e674eaf9c870d349424dd1`, summarized in `outputs/compatibility/sglang-metrics.md`. Raw vLLM `metrics` and complete raw SGLang `sglext` objects remain saved, including arrays and unknown extension fields. Parsed timestamped stream events also remain intact. Unsupported multi-choice arrays are not pooled or guessed; requests with `n != 1` are rejected by this bounded harness.

| Normalized field | vLLM source | SGLang interpretation |
|---|---|---|
| `num_spec_steps` | Server field | `spec_verify_ct`, measured per-request verification rounds |
| `num_accepted_draft_tokens` | Server field | `spec_num_correct_drafts`, verifier-accepted before terminal grammar trimming |
| `num_draft_tokens` | Server proposals | Unavailable; remains null |
| `num_verified_draft_tokens` | Server verified proposals | Unavailable; remains null |
| `num_draft_tokens_nominal` | Unavailable | `spec_num_proposed_drafts`, configured candidate width × request verification rounds |
| `draft_acceptance_rate` | Server field / actual proposals | Null because actual proposals are unavailable |
| `nominal_draft_acceptance_rate` | Unavailable | Accepted / nominal proposals |
| `mean_acceptance_length` | Server field | Explicitly derived `1 + accepted/rounds`, with one nominal bonus per round |
| `server_reported_mean_acceptance_length` | Raw server metrics retained | `spec_accept_length`, defined by SGLang as completion tokens / verification rounds |

SGLang accepted tokens can include a suffix removed by terminal grammar/EOS/length handling; they are not necessarily useful emitted tokens. Summing per-request verification rounds across concurrent requests does not count physical batched target forward calls. Nominal SGLang acceptance rates and vLLM actual-proposal rates must not be ranked as interchangeable metrics.

Counts and histograms are validated for nonnegative integer types and internal consistency. If present and nonempty, SGLang histogram bins must sum to rounds and their index-weighted sum must equal accepted drafts. Invalid or missing extensions remain unavailable, with a reason and raw source preserved. Missing instrumentation is an evidence gap, not proof the engine lacks speculation. Repeated detail snapshots use the last object and are never added together.

The long-quality active-speculation check accepts positive SGLang verification rounds plus positive nominal candidate counts as evidence of activity; it still leaves actual proposal/verification counts unavailable. Activity is distinct from positive acceptance and measured acceleration.

## Scheduler and capacity telemetry

Relevant original Prometheus names/labels/values are retained under each sample's `server`; a separate `normalized_server` holds selected evidence.

| Signal | vLLM | SGLang |
|---|---|---|
| Running requests | `num_requests_running` | `num_running_reqs` |
| Waiting requests | `num_requests_waiting` | `num_queue_reqs` |
| Capacity-disruption counter | `num_preemptions_total` | `num_retracted_requests_total` |

The SGLang old retraction gauge is not used as an event counter. Configuration gauges such as `spec_num_steps` and `spec_num_draft_tokens` are retained as raw context and are not normalized into measured token counts. Rank 0 and absent/empty-priority total series are selected, avoiding per-priority or replicated-rank double counting in this single-GPU scope. Counter decreases anywhere in the observed interval are flagged as resets.

`bench-v2/capacity_evidence.py` correlates the chosen engine's running gauge with the two stream-interval intersection and checks zero measured preemptions/retractions. Missing/reset counters do not pass. The old `no_observed_preemptions` field is preserved for compatibility, with an explicit engine/interruption-kind label; SGLang retraction and vLLM preemption are not claimed to be identical scheduler events.

SGLang gauges update at prefill, periodic decode logging, and idle transitions. Faster scraping does not create per-step freshness. The observed overlap remains supporting evidence and should be interpreted with the server's update cadence and actual response timing.

## GPU memory

Primary memory evidence is now **NVML whole-device `total - free`**, in bytes. Each sample separately retains NVML's reported `used`, total, free, utilization, and power where available. Healthy NVML sampling requires no `nvidia-smi` subprocess. `pynvml` is optional for import but required for a successful budget gate; the primary reports it installed in both candidate environments.

If NVML fails, a clearly labeled `nvidia_smi_used_fallback` sample provides diagnostics. Its lower `memory.used` definition is not equivalent to this goal's conservative ceiling. Fallback peaks are separate, do not populate the primary peak, and cannot pass the memory gate. Mixed primary/fallback coverage is also marked incomplete. Bench, capacity, and quality runs require complete primary memory evidence to report an overall budget pass. Functional smoke checks remain feature-only checks, as before.

Sampling is still not an allocation hard cap. The independent supervisor guard remains required, and any guard violation overrides client-sampler results. The updated `AGENTIC-003-FAILURE.md` now records the observed ~0.665 GB NVML/`nvidia-smi` accounting offset and the late 0.566 GB NVML increase; it no longer attributes their discrepancy solely to sample timing.

## Reproducibility and local checks

Main benchmark manifests now record version 2 and hashes for every sibling harness Python file plus any external task file. The comparison helper preserves actual/nominal denominator distinctions, records engine identity, and suppresses paired speedup when main-harness hash/version differs. It does not automatically certify server/tokenizer/template equivalence.

Validation: **26 benchmark tests and seven quality-probe tests pass locally**. Coverage includes both engine wire formats, raw extension preservation, arrays, repeated snapshots, missing/invalid metrics, histogram invariants, pre-trim acceptance semantics, scheduler mappings, counter resets, both capacity evidence paths, NVML primary sampling, fallback/mixed-coverage rejection, and the existing smoke/tool/tokenizer/quality regressions. All CLI entry points load. No endpoint or GPU was contacted; real SGLang wire/metrics validation remains a primary-owned runtime gate.
