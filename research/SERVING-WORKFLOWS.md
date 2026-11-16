# Serving sweeps and the additional skill references

Checked November 16, 2026. These are source-reviewed procedures to adapt inside the existing experiment controller. They are not installed skills or evidence that the deployed vLLM wheel exposes every option. Preserve [the active goal](../OPTIMIZATION-GOAL.md), its baseline rollback and its 70,000,000,000-byte ceiling.

## Which reference answers which question?

| Question | Precise entry point | Useful scope and limitation |
| --- | --- | --- |
| What environment and workload facts should be collected? | ForgetMeAI [`SKILL.md`](https://github.com/ForgetMeAI/local-inference-optimizer-skill/blob/06bc24b92dc715996d3762b520e93184cfdae93a/SKILL.md), hardware discovery and bottleneck sections | Useful initial checklist. Generic engine rankings do not establish Ripple/NVFP4/SM120 compatibility or override the concrete SGLang adapter restriction. |
| How do I send a repeatable native serving benchmark? | Official vllm-skills [`vllm-bench-serve/SKILL.md`](https://github.com/vllm-project/vllm-skills/blob/c99623410c1531148ff9b39fe1dcb27efbf4bf23/plugins/vllm-skills/skills/vllm-bench-serve/SKILL.md) | HTTP benchmark flags, dataset/load choices, detailed output. Set both `--backend openai-chat` and `--endpoint /v1/chat/completions`. Verify installed CLI options. |
| How do I choose synthetic lengths or test prefix reuse? | Official [`vllm-bench-random-synthetic`](https://github.com/vllm-project/vllm-skills/blob/c99623410c1531148ff9b39fe1dcb27efbf4bf23/plugins/vllm-skills/skills/vllm-bench-random-synthetic/SKILL.md), [`vllm-prefix-cache-bench`](https://github.com/vllm-project/vllm-skills/blob/c99623410c1531148ff9b39fe1dcb27efbf4bf23/plugins/vllm-skills/skills/vllm-prefix-cache-bench/SKILL.md) | Resource characterization and prefix reuse are distinct from semantic task evaluation and independent-window capacity. |
| How do I preserve operational evidence? | Magnus [`vllm/SKILL.md`](https://github.com/magnus919/agent-skills/blob/3b5309ec191139437c7c589fbd231e6be9d9e532/vllm/SKILL.md), [`references/04-benchmarking.md`](https://github.com/magnus919/agent-skills/blob/3b5309ec191139437c7c589fbd231e6be9d9e532/vllm/references/04-benchmarking.md), `templates/serving-config.md`, `templates/benchmark-run-record.md` | Records, rollback and matched comparisons. Research date November 8; 0.26-era release examples require rechecking against the installed Ripple-capable version. |
| How do I sweep server settings? | vLLM [`docs/benchmarking/sweeps.md`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/benchmarking/sweeps.md), [`serve.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/benchmarks/sweep/serve.py), [`server.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/benchmarks/sweep/server.py) | Process-owning sweep with reusable base commands and explicit parameter lists. Owns restarts/cache resets; use only on the experiment deployment. |
| What does the older shell autotuner optimize? | [`benchmarks/auto_tune/README.md`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/benchmarks/auto_tune/README.md), [`auto_tune.sh`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/benchmarks/auto_tune/auto_tune.sh) | Scheduler grid and request-rate search. Broad process killing makes it unsuitable unmodified here. |
| How do I search client workloads independently of the engine? | AIPerf [`docs/tutorials/sweeps.md`](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/tutorials/sweeps.md), [`adaptive-search.md`](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/tutorials/adaptive-search.md) | Load exploration and repeated trials. Does not select Ripple server flags or enforce our GPU residency ceiling. |
| How do I compare draft acceptance and live multi-turn traces? | AIPerf [`spec-decode-acceptance.md`](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/reference/spec-decode-acceptance.md), [`conversation-context-mode.md`](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/reference/conversation-context-mode.md) | Payload normalization and replay/live-history semantics. Matching server support required. |

The user-supplied moving documentation links are [vLLM stable sweeps](https://docs.vllm.ai/en/stable/benchmarking/sweeps/) and [AIPerf latest](https://docs.nvidia.com/aiperf/latest/). The latter identified its latest version as 0.13.0 when read. Use pinned sources for reproducible investigation; release documentation and repository HEAD can differ.

## Native vLLM sweep: after the baseline gate

`vllm bench sweep serve` receives base server and benchmark commands plus optional JSON lists of variants. Both lists form a Cartesian product. It supports dry-run, resume, repeated runs, unmeasured warmup and failure records. Server configuration changes restart the server; benchmark variants reuse it. The primary agent must deliberately give it ownership of the isolated experiment process. [Procedure](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/benchmarking/sweeps.md), [implementation](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/benchmarks/sweep/serve.py).

Proposed use, subject to the installed command's `--help`:

1. Freeze the complete known-good launch, revisions, parsers, FP8 KV choice, speculative configuration, memory controls and separate experiment port. Retain the user's baseline launch material.
2. Build a small candidate list changing one scheduler knob at a time from the verified two-request configuration. Keep `max_model_len=131072` and required precision fixed. Do not copy high-concurrency examples.
3. Keep general/reasoning/code/tool tasks in the project harness. Use native sweeps for controlled scheduler/load experiments, then re-run semantic tasks for finalists.
4. Preview expanded commands. This is a construction pattern, not a ready-to-launch Ripple configuration:

   ```bash
   vllm bench sweep serve \
     --serve-cmd "$EXPERIMENT_SERVE_COMMAND" \
     --bench-cmd "$FIXED_BENCHMARK_COMMAND" \
     --serve-params candidate-server-params.json \
     --bench-params bounded-workloads.json \
     --num-runs 3 --warmup-num-prompts 2 \
     --output-dir experiment-results \
     --experiment-name ripple-scheduler \
     --dry-run
   ```

5. Reject every candidate that fails a hard goal, regardless of throughput. Repeat finalists in alternating order and include paired 128K residency. Monitor launch, graph capture, prefill, decode and drain.

The source creates a separate subprocess session and kills that process group on exit. It enables vLLM development mode for reset endpoints and resets prefix, multimodal and encoder caches after benchmarks. `--after-bench-cmd` replaces that behavior. Record the actual cache policy for warm-prefix studies. Detached workers are outside cleanup scope. [VllmServerProcess implementation](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/benchmarks/sweep/server.py).

`serve_workload` tries serial requests, then the whole benchmark batch together, then intermediate loads. Avoid an accidental all-at-once long-context calibration beyond intended concurrency: explicit bounded variants are preferable for the initial gate. Its concurrency and request-rate modes impose different load patterns. [Workload explorer](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/benchmarks/sweep/serve_workload.py).

`plot_pareto` divides aggregate output throughput by concurrency to form a per-user proxy. This is useful for capacity charts but does not replace measured per-request decode rate or TPOT with unequal lengths, queueing or changing active concurrency. [Plot implementation](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/benchmarks/sweep/plot_pareto.py).

## The shell auto_tune script needs adaptation

The shell tuner searches `max_num_seqs × max_num_batched_tokens`, runs an infinite-rate benchmark, and reduces request rate when p99 end-to-end latency exceeds a limit. It saves logs and a best result, then profiles that candidate. It illustrates constrained scheduler search, not general kernel or speculative-decoding optimization. [Description](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/benchmarks/auto_tune/README.md).

Its implementation repeatedly runs `pkill -if "vllm serve"`, including before trials and at final cleanup. Running it beside the working baseline would violate preservation. Its constructed command needs explicit adaptation for Ripple parsers, Red Hat compression, FP8 KV, speculation and memory controls. On GPU it skips the memory-utilization search, leaving an unset value to engine defaults. It has no project-specific VRAM watchdog. Reuse the search idea inside the scoped experiment controller; do not run it unmodified. [Actual script](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/benchmarks/auto_tune/auto_tune.sh).

## AIPerf: bounded workloads and useful records

The pinned docs distinguish grid, paired/zip, named-scenario, space-filling and adaptive searches. For this deadline, named scenarios or a narrow grid provide an inspectable first pass. Multi-run repeats each variant; include that multiplier in the budget. Client load parameters do not substitute for server scheduler settings. [Sweep modes](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/tutorials/sweeps.md).

Adaptive search supports numeric integer/real dimensions rather than categorical model/backend choices. Single-objective CLI differs from YAML multi-objective configuration. Optuna is included; BoTorch acquisition paths need the optional stack, and an unavailable implicit BoTorch default can fall back to TPE. Record the actual client version and planner. [Limits](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/tutorials/adaptive-search.md).

Optimization constraints are not a safety controller: objective thresholds establish Pareto reference points, soft outcome constraints steer acquisition, and SLA filters determine post-hoc eligibility. None prevents a proposed trial from exceeding memory. Enforce residency and admission independently. [Constraint semantics](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/sweeping/bayesian-optimization.md).

The acceptance adapter reads vLLM's `metrics.speculative_decoding`, including trailing streaming usage, into a common record. Zero-step requests are excluded from acceptance averages; count them separately. Multi-sequence responses lack attributable records. SGLang tree proposals count nodes differently from chain drafting, so raw percentages may not be comparable. Missing data means unavailable. [Adapter semantics](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/reference/spec-decode-acceptance.md).

**A documented version mismatch:** AIPerf's inspected page describes vLLM proposals as excluding grammar-invalidated drafts, but our pinned vLLM documentation explicitly includes those proposals and adds `num_verified_draft_tokens`. It states `proposed >= verified >= accepted`. Treat the actual server revision and raw response as authoritative. Preserve all three counts, steps, histogram and draft shape; do not silently inherit the older client narrative. [vLLM wire contract](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/features/speculative_decoding/acceptance_metrics.md), [AIPerf description](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/reference/spec-decode-acceptance.md).

For agentic tasks, decide whether later turns use canned assistant history or responses generated during this run. AIPerf documents incremental and complete-message-array modes, with or without recorded responses. Live-response mode can carry generated text/tool calls forward; prepared full-history replay measures a different workload. Tool execution, schema validity and task success still need the project evaluator. [Conversation modes](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/reference/conversation-context-mode.md).

## What to reuse from the third-party skills

Use ForgetMeAI's hardware/workload inventory and bottleneck classification as questions to answer with measurements. Its broad SGLang preference for long context is a heuristic, not an implementation check. It supplies no Ripple-specific fix and does not justify replacing required quantization or reducing requested context. [Skill](https://github.com/ForgetMeAI/local-inference-optimizer-skill/blob/06bc24b92dc715996d3762b520e93184cfdae93a/SKILL.md).

Use Magnus's configuration/run records and distinction between liveness, generation and matched performance evidence. Recheck parser examples against Ripple's actual recipe. Existing user authorization and saved preservation rules govern operational scope; reading this reference creates no additional approval requirement. [Skill](https://github.com/magnus919/agent-skills/blob/3b5309ec191139437c7c589fbd231e6be9d9e532/vllm/SKILL.md).

Use official vllm-skills for focused command construction and output saving. Keep synthetic, prefix-sharing and agentic results separately labeled. The winning deployment remains the fastest measured configuration that passes every hard gate.

