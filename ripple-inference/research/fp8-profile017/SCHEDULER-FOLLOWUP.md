# Concurrent partial prefill at the exact vLLM pin

Source-only verdict: **use `--long-prefill-token-threshold` for a bounded fairness
trial. Do not pass `--max-num-partial-prefills` or
`--max-long-partial-prefills`: neither field/flag exists in this pin's engine args,
SchedulerConfig or V1 scheduler.** This is not a case of valid flags being ignored.

Exact source: `2deea9af98f5d26334fa98cde44df2db4a09ba72`. No GPU or server changes
were made for this audit, and no upstream test was executed locally.

The real supported flags are:

```text
--max-num-batched-tokens 2048
--long-prefill-token-threshold 1024
```

Compare this to the separate chunk2048-only control, holding all other serving
parameters fixed. Do not combine it with width/backend changes. The cap defaults
to0 (disabled), is ignored with a lone eligible request or disabled chunked
prefill, and caps both already-running requests and newly admitted waiting
requests when more than one request is eligible. In the two-long-prompt case it
can leave budget for the second prompt in the same step. Existing tests explicitly
exercise multiple concurrent partial prefills with prefix caching both on/off.

Correction to the initial cautious reservation note: DFlash inherits
`max_num_new_slots_for_drafting=0`; its extra8 query rows at width7 belong to the
separate draft pass/KV lookahead. It does not deduct8 per request from the target's
input budget. For two admitted, unfinished long text prompts with sufficient KV
space,2048 total input budget and1024 cap can therefore schedule1024+1024. Prompt
tails, cache allocation, lookahead alignment or other requests can still change
the actual allocation. Ripple's full/SWA cache groups flow through the existing
KV allocator; no source branch disables this threshold for DFlash or hybrid KV.

`--long-prefill-token-threshold-adaptive` is also real. It changes the effective
cap to `max(configured_cap, input_budget // eligible_request_count)`. It is
redundant for exactly two eligible requests with2048 budget and1024 threshold.
Start with the static threshold to keep the comparison simple.

This knob has a tradeoff: after one request begins decode, the remaining prefill
can still be capped at1024 while the decoder uses approximately8 target rows,
leaving some of a2048 budget unused. It may improve interleaving/leading-stream
TPS while delaying the lagging prompt. It is not a promise of better aggregate
TPS or TTFT. Record both request TTFTs, mixed prefill/decode output rates, C2
decode throughput, request correctness/natural completion, preemptions and the
whole-device70,000,000,000-byte ceiling. Distinct near128K prompts and the existing
cold/warm protocol remain necessary.

Evidence locations:

- `vllm/engine/arg_utils.py:1810`: both real threshold CLI flags.
- `vllm/config/scheduler.py:104`: semantics/defaults; line112 adaptive option.
- `vllm/v1/core/sched/scheduler.py:750`: applies only with multiple eligible
  requests; line760 adaptive floor; lines818 and1357 running/waiting caps.
- Scheduler lines719–720 and981/1605: input budget and drafting-slot accounting.
- `vllm/v1/worker/gpu/spec_decode/speculator_config.py:139`: extra input slots
  default0; `dflash/config.py` inherits it while declaring separate lookahead.
- `tests/v1/core/test_scheduler.py:1809`: concurrent partial requests; line1881
  onward lone-request and adaptive-cap cases. These are source evidence, not a
  runtime qualification of this model/configuration.

[Pinned scheduler source](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/sched/scheduler.py#L750),
[pinned tests](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/tests/v1/core/test_scheduler.py#L1809).
