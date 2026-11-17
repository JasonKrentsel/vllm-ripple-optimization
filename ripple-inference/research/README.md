# Ripple inference engineering reference

Checked November 16, 2026. Use this guide to find the right original source, make a bounded engineering change, and retain evidence that another agent can reproduce. The active constraints and deadline live in [the optimization goal](../OPTIMIZATION-GOAL.md); measured deployment status belongs in the goal's experiment artifacts, not in this research snapshot.

The immediate path is vLLM with the exact Red Hat checkpoint. The published Ricursive SGLang adapter requires an integration change before it can serve those quantized weights with FP8 KV. That is a compatibility gate, not a claim about which engine is faster. Source support must still become a passing runtime test. [SGLang model adapter](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/model.py), [launcher](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/serve.py).

## Start with the question

| Question | Read first | Then inspect or measure |
| --- | --- | --- |
| Can this exact checkpoint run? | Red Hat config and vLLM Ripple recipe | Registry, weight loader, quantization dispatch, one real response |
| Will two 128K requests fit? | Model geometry and hybrid KV manager | Final startup pools, target plus draft allocation, concurrent near-limit peak memory |
| Is speculation helping? | vLLM acceptance metrics and DFlash2 implementation | Real acceptance by workload, draft/verify time, task completion time |
| Why is prefill slow? | Engine tuning and profiler guide | Actual prefill shapes, GEMMs, attention backend, chunk size, scheduling interference |
| Why is decode slow? | Same guide, using long-context decode traces | Memory traffic, launch gaps, target verification, draft overhead, attention length |
| Which kernel should change? | BBuf profiler analysis, NVIDIA casebook | Caller eligibility, runtime dispatch, measured time share, representative shapes |
| How should a kernel change be tested? | KDA flow, kernel-skills test plan | Numerical reference, boundary shapes, sanitizers, warmed standalone timing, integrated A/B |
| How do I recover the evidence? | [Source index](SOURCE-INDEX.md) and `sources.json` | Exact revision, path, snapshot hash, original source and current upstream diff |

The source index contains immutable GitHub/Hugging Face links and local snapshot paths. Commands below are inspection or workflow examples; they are not a validated Ripple launch configuration.

## Hardware and checkpoint facts that constrain the search

RTX PRO 6000 Blackwell Server, Workstation and Max-Q editions are compute capability 12.0, as is RTX PRO 5000 Blackwell. B200 is 10.0 and B300 is 10.3. Treat an SM100 optimization as a candidate to investigate, not an SM120 implementation. The official tuning guide also distinguishes occupancy and shared-memory capacities between these architectures. [GPU capability table](https://developer.nvidia.com/cuda/gpus), [Blackwell tuning guide](https://docs.nvidia.com/cuda/blackwell-tuning-guide/index.html), [CUTLASS SM120 section](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/blackwell_functionality.html).

The Red Hat export uses `compressed-tensors`, FP8 attention projections and NVFP4 MLP projections. It is different from Ricursive's larger ModelOpt NVFP4 export with BF16 attention projections. Its config has no stored KV quantization scheme (`kv_cache_scheme: null`); choosing FP8 KV therefore requires explicitly understanding runtime scale behavior. The target has 80 layers, eight KV heads, head dimension 128, and a repeating four-sliding/one-full pattern: 64 local layers with a 1,024-token window and 16 full-attention layers. [Red Hat model card](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/README.md), [exact config](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json).

The BF16 DFlash2 checkpoint has five layers, eight KV heads and head dimension 128: four sliding layers with a 4,096-token window and one global NoPE layer. Its config declares 131,072 maximum positions, 16-token blocks, target hidden-state taps, grouped convolutions and a candidate selector. These fields are part of the model, not optional performance embellishments. [Draft config](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/config.json), [draft model card](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/README.md).

### Memory arithmetic is a diagnostic lower bound

For conventional K and V storage, one layer's payload is `2 × KV_heads × head_dim × bytes_per_element × retained_tokens`. Applying the target's hybrid geometry, assuming true window eviction and one-byte FP8 payload, gives:

`target KV bytes/request = 2 × 8 × 128 × (16 × context_tokens + 64 × min(context_tokens, 1024))`.

At 131,072 total tokens this is 4.125 GiB per request, or 8.25 GiB for two independent requests. At 262,144 it is 8.125 GiB per request. These are calculations from the checkpoint geometry, excluding scale storage, page/group padding, lookahead, allocator reservations and implementation-specific cache behavior. A server that retains full histories for nominal sliding layers can allocate much more. Read the actual hybrid pool logic and final capacity logs. [Model geometry](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json), [vLLM hybrid KV design](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/design/hybrid_kv_cache_manager.md).

The draft has its own KV and possibly hidden-state/context workspaces. A geometry-only BF16 draft estimate with full history in its global layer is 0.5625 GiB per 128K request, excluding those other buffers. A bounded draft window changes this calculation. The downloaded target and draft total about 51.88 decimal GB on disk; disk size is not an exact GPU residency measurement. Do not convert these lower bounds into a promised concurrency number.

The goal's 70 GB ceiling is **70,000,000,000 bytes**, approximately 65.19 GiB. Preserve that distinction in logs and formulas. The engine's memory fraction, explicit KV allocation, observed whole-device usage and transient peak are separate quantities. [vLLM cache configuration](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/config/cache.py), [BBuf capacity workflow](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS/blob/ecfadca7e60a26105c72dfa384b4617c7d26ba44/skills/llm-serving-capacity-planner/SKILL.md).

## Engine implementation map

### vLLM

Start with the pinned [Ripple recipe](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/recipes/models/ricursiveAI/Ripple-65B-Preview.yaml). It records a minimum version of 0.33.0 and `nightly_required: true` at this snapshot, plus Ripple reasoning/tool parsers and a DFlash speculative configuration. Its listed hardware verification is not an SM120 validation. Capture the installed version, build SHA/image digest and `vllm serve --help`; a wheel can lag the source tree.

The important implementation boundaries are:

| Source | Inspect for |
| --- | --- |
| [`vllm/model_executor/models/ricursive.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/model_executor/models/ricursive.py) | Ripple attention, gates, activation clipping, weight mapping and target capture interfaces |
| [`ricursive_dflash2.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/model_executor/models/ricursive_dflash2.py) | `RicursiveDFlash2ForCausalLM`, NoPE layer treatment, context-RoPE restoration |
| [`qwen3_dflash2.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/model_executor/models/qwen3_dflash2.py) | Shared draft implementation, context preparation, selector/convolution behavior and buffers |
| [`vllm/config/cache.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/config/cache.py) | `CacheConfig`, KV dtype, explicit KV bytes, extensible allocation and memory-fraction interaction |
| [`linear/nvfp4/flashinfer.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/model_executor/kernels/linear/nvfp4/flashinfer.py) | `is_supported` guards and actual W4A4 versus W4A16 backend selection |
| [`linear/nvfp4/cutlass.py`](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/model_executor/kernels/linear/nvfp4/cutlass.py) | CUTLASS NVFP4 support and SM120 integration |

One consequential distinction in the inspected FlashInfer integration: the W4A16 CuTe-DSL class admits SM12x, while the W4A4 CuTe-DSL and TRT-LLM NVFP4 classes have SM10x family guards. A shared library name or `NVFP4` label does not establish the same numerical path. Do not silently switch the requested activation precision in order to select a faster kernel. Prove selection with startup evidence and a trace. [Dispatch source](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/model_executor/kernels/linear/nvfp4/flashinfer.py).

Use the [tuning guide](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/configuration/optimization.md) for batching, chunked prefill, graph/compile modes and memory behavior. The inspected current source documents extensible KV sizing and different defaults from many older articles. An explicit KV byte override also changes allocation behavior. Read the deployed code and logs rather than copying a historical `0.90` utilization recommendation.

For FP8 KV, distinguish a selected dtype from calibrated scales. The current official guide describes default scales and dataset calibration, including backend-specific restrictions on per-head scales. Validate long-context quality and the exact supported scale route; do not assume the weight checkpoint includes KV calibration. [FP8 KV documentation](https://docs.vllm.ai/en/latest/features/quantization/quantized_kvcache/).

### SGLang

Generic SGLang has DFlash and quantization machinery, but the author-supplied Ripple adapter is a separate gate. At the pinned base-model revision, `RicursiveForCausalLM.__init__` rejects `quant_config` and checkpoint `quantization_config`; `serve.py` rejects non-BF16 KV. A generic NVFP4 engine flag does not bypass that missing implementation. [Adapter](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/model.py), [launcher](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/serve.py).

The published recipe is for BF16 target plus BF16 draft on two B200 GPUs with SGLang 0.5.19. It uses a 1Mi target context and a 16Ki bounded draft window, with an explicit positional-length override. Thus the draft's 128K config is not necessarily an absolute runtime horizon, but this recipe does not establish quantized SM120 compatibility or long-context quality for our configuration. Preserve the author adapter's attention fixes and strict weight-loading checks when evaluating any future port. [Published recipe](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/README.md).

For future SGLang work, the primary reading order is [server arguments](https://github.com/sgl-project/sglang/blob/045c9fbb6e58155086205ec004153b0a0a78d324/docs/docs/advanced_features/server_arguments.mdx), [tuning](https://github.com/sgl-project/sglang/blob/045c9fbb6e58155086205ec004153b0a0a78d324/docs/docs/advanced_features/hyperparameter_tuning.mdx), [speculative decoding](https://github.com/sgl-project/sglang/blob/045c9fbb6e58155086205ec004153b0a0a78d324/docs/docs/advanced_features/speculative_decoding.mdx), then [benchmarking/profiling](https://github.com/sgl-project/sglang/blob/045c9fbb6e58155086205ec004153b0a0a78d324/docs/docs/developer_guide/benchmark_and_profiling.mdx). Record resolved `mem_fraction_static`, final target/draft token pools, prefill chunking, request admission and graph sizes. These knobs are not one-for-one equivalents to vLLM settings. Within this goal, a required model-support port is an exclusion, not an optimization project.

## What the supplied agent repositories actually provide

These are references and tooling choices. Reading a repository does not install it, run its agents, or authorize its external actions. Select the smallest relevant part after classifying the problem.

| Resource | Useful entry points and procedure | Scope and limits |
| --- | --- | --- |
| [BBuf AI-Infra skills](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS/blob/ecfadca7e60a26105c72dfa384b4617c7d26ba44/README.md) | `llm-serving-auto-benchmark`, `llm-serving-capacity-planner`, `llm-torch-profiler-analysis`; use model-history dossiers for prior PR evidence | The benchmark skill is a playbook plus config validator/result comparator, not a turnkey launcher. It requires normalized results and actual CLI validation. |
| [LLM Serving Autoresearch](https://github.com/PrimaLabs-AI/llm-serving-autoresearch-wiki/blob/d16011665dbea0847723076f3862af21552139ab/README.md) | `benchmark_harness.py`, `wiki/workloads/`, hypothesis/observation history; keep unsuccessful experiments | Experimental workflow. Its broad claims of near-optimality and engine superiority do not establish Ripple performance. |
| [Agent Skills for Compute](https://github.com/dtunai/agent-skills-for-compute/blob/34cde0c5d9695c0249bb6ed58f97d5938e101244/README.md) | `skills/triton/`, `skills/flashinfer/`, `skills/cutile/`, `skills/ray/` for a topic introduction | Community reference collection; version statements and generic examples require verification against the deployed stack. |
| [PyTorch KernelAgent](https://github.com/meta-pytorch/KernelAgent/blob/e0647170da36ef9b059ac0bd3d60103aa4ed378b/README.md) | `Fuser.auto_agent`, `Fuser.pipeline`, `.fuse/` and `.optimize/` artifacts; provide a reproducible operator problem and verification | Kernel synthesis/optimization framework, not a complete serving-engine optimizer. Its published 1.56× result is on 100 KernelBench L1 tasks against default `torch.compile`, not a Ripple serving result. |
| [KDA](https://github.com/NVlabs/kda/blob/acdd79343c5e9d0c7cb96289f26fd3f1051ce785/docs/agent-flow.md) | Task contract → draft → executable plan → candidate → correctness → measurement → promotion record | Reusable research workflow. Keep implementation in a task workspace with separate baseline and candidate. |
| [KDA-Pilot](https://github.com/BBuf/KDA-Pilot/blob/bac966ba09fe22f6220ff527c7c3555e539d5fe6/llm/README.md) | Runtime kernel API shape capture, `baseline/`, `solution/`, `bench/workloads.json`, evidence and NCU artifacts | Existing LLM tasks originate in B200 SGLang runs. Reuse the capture discipline; derive Ripple/SM120 shapes separately. |
| [Kernel Opt Agent](https://github.com/minho-fan/kernel-opt-agent/blob/21f10bbe3c2dc854e533b62fcd306186f88c76c6/skills/kernel-loop/SKILL.md) | `kernel-KBS`, `kernel-benchmark`, `kernel-profile`, `kernel-loop`; one hypothesis per iteration | Useful compact loop with preserved versions. Its installation and dependencies are separate from reading the skill. |
| [KernelWiki](https://github.com/mit-han-lab/KernelWiki/blob/b6b4301f15e8ce6955a56776690643ce5db369e6/README.md) | `scripts/query.py`, `get_page.py --follow-sources`, `grep_wiki.py`, version-claim registry | Primarily SM100/SM90. Its audited PR corpus and later documentation refresh have different cutoffs. Follow the underlying pinned sources. |
| [kernel-skills](https://github.com/tensormux/kernel-skills/blob/7b7337a123f8711aa8e3d0452351d8fd30dde4b7/README.md) | `skills/inference/`, `skills/quantization/`, `skills/patterns/`; pair an operator playbook with `write-kernel-test-plan` | Engineering instructions, not evidence that a particular new kernel is correct or faster. |
| [Awesome Kernel Agent](https://github.com/youyve/awesome-kernel-agent/blob/fbbb981d466ce7d281f3520cd468b02cff3ca3a0/README.md) | Catalog and evidence links for discovering alternatives | Discovery layer only. Use original papers/code for implementation or benchmark claims. |
| [AMD Magpie](https://github.com/AMD-AGI/Magpie/blob/be791cc1dbeb03a462c156dd415707e66f2728d2/skills/magpie/SKILL.md) | Benchmark → trace analysis → source mapping → kernel analyze/compare → end-to-end benchmark | Advertises CUDA and NVIDIA paths, but the inspected compatibility matrix qualifies AMD hardware; SM120 needs validation. Its built-in PyTorch finite-output check alone is not numerical equivalence. |
| [NVIDIA performance skills](https://github.com/NVIDIA/TensorRT-LLM/blob/2c5daa2924338200b8cbd0170f33d151c5e949a8/.claude/skills/perf-optimization/SKILL.md) | `perf-analysis`, `perf-optimization`, `perf-optimization-casebook`; classify then match applicability signals | TensorRT-LLM workflows. Borrow diagnosis, evidence and rollback structure; engine-specific specialists and flags are not vLLM drop-ins. |
| [HF Kernel Builder skills](https://github.com/huggingface/kernels/blob/91196ce248da8f6b9e0237e8fa00d0eeaec90f7e/docs/source/cli-skills.md) | `kernel-builder/skills/{cuda,triton,rocm,xpu,cpu}-kernels`; build metadata, bindings, testing and packaging | Useful when shipping a reusable kernel package. Choose the architecture and integration path explicitly. |
| [NVIDIA skills catalog](https://github.com/NVIDIA/skills/blob/78c6f0c6aac2da84aa1d6b117899875eebf439d6/README.md) | Route from the catalog to the owning product repository and skill | Catalog content can move; the product repository and revision are the implementation reference. |
| [TileGym](https://github.com/NVIDIA/TileGym/blob/e5f28379af8036e711dee42af929a04837509703/skills/tilegym-cutile-autotuning/SKILL.md) | Tune once, retain best configuration and kernel object, launch directly; architecture-specific search spaces | Use for a measured CuTile candidate. In-place operations need isolated inputs during tuning; do not put tuning or recompilation on the serving hot path. |

For the KernelAgent number's exact scope, consult the [PyTorch evaluation post](https://pytorch.org/blog/kernelagent-hardware-guided-gpu-kernel-optimization-via-multi-agent-orchestration/). For Magpie qualification, consult the [compatibility matrix](https://github.com/AMD-AGI/Magpie/blob/be791cc1dbeb03a462c156dd415707e66f2728d2/docs/reference/compatibility-matrix.md) and [API reference](https://github.com/AMD-AGI/Magpie/blob/be791cc1dbeb03a462c156dd415707e66f2728d2/docs/reference/api-reference.md). These qualifications supersede the broad rankings in the pasted source list.

### Retrieval examples after a deliberate checkout

```bash
# From a pinned KernelWiki checkout
python3 scripts/query.py --tag nvfp4 --type kernel --compact
python3 scripts/get_page.py kernel-nvfp4-gemm --follow-sources

# From a pinned BBuf skills checkout
python3 skills/llm-serving-capacity-planner/scripts/capacity_analyzer.py \
  --log-file /path/to/server.log --format json
python3 skills/llm-torch-profiler-analysis/scripts/analyze_llm_torch_profile.py \
  --framework vllm --input /path/to/worker.trace.json.gz
```

Read each command's help at the selected revision. KernelWiki's [primer](https://github.com/mit-han-lab/KernelWiki/blob/b6b4301f15e8ce6955a56776690643ce5db369e6/references/primer.md) routes by symptom, hardware feature and technique. The BBuf [source contracts](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS/blob/ecfadca7e60a26105c72dfa384b4617c7d26ba44/docs/upstream-source-contracts.md) are dated audits of named upstream revisions; their update date is not a guarantee about a newer installed wheel.

## Benchmarking that answers the deployment question

For the subsequently supplied vLLM skills/sweep tools, shell autotuner, AIPerf search docs, ForgetMeAI and Magnus references, use [Serving workflows](SERVING-WORKFLOWS.md). It explains process ownership, cache resets and why the shell autotuner cannot run unmodified beside the preserved baseline.

[AIPerf](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/README.md) supplies an engine-independent HTTP load generator with concurrency, request-rate and trace-replay modes. Read its [timing modes](https://github.com/ai-dynamo/aiperf/blob/fc7d61eafa813d53c8c6056de5b64648cb60d843/docs/benchmark-modes/timing-modes-reference.md) before comparing runs. [GuideLLM](https://github.com/vllm-project/guidellm/blob/22b502958a40d240d5d47cac9d8b82c45602a83d/docs/en/getting-started/benchmark.md) supplies benchmark strategies and constraints; its inspected current CLI is `guidellm run` with registry-style `kind=...` options. Older `guidellm benchmark` examples are not a current contract. Read its [metrics definitions](https://github.com/vllm-project/guidellm/blob/22b502958a40d240d5d47cac9d8b82c45602a83d/docs/en/guides/metrics.md). Pick one HTTP harness for cross-engine comparisons and keep native-client results separately labeled.

A generated fixed-length prompt is useful for load characterization, but it does not establish agentic performance. Use actual tools that return results, coding tasks with executable checks, checkable reasoning, schema validation, and multi-turn histories. Save workload fixtures and random seeds. Distinguish successful completion time from raw output throughput: a faster wrong answer or invalid tool call is a failure.

Measure independent dimensions rather than one headline:

- Cold prefill and prefix reuse; long-context decode after representative KV growth.
- One active request, two active requests and any higher admitted concurrency.
- Reasoning tokens, final-answer tokens and complete task duration.
- Plain text, constrained JSON and tool-calling modes with speculation status recorded.
- Clean unprofiled timing and separate diagnostic traces.

Use repeated matched runs and controls when differences are close to noise. Keep compile time, first-use autotuning and warmup out of steady-state numbers, while reporting startup latency separately. Serialize benchmarks on this single GPU. Concurrent research agents must not become concurrent GPU workloads. This is the measurement protocol proposed for our experiment, not a claim that a cited project already validated Ripple.

### Draft acceptance and streaming accounting

The pinned vLLM source documents `--per-request-spec-decode-metrics summary|detailed`. With one generated sequence per request, `metrics.speculative_decoding` can report proposed, verified and accepted draft tokens and verification steps. Streaming metrics ride the final usage chunk when usage reporting is enabled. The interface is experimental; an older build can lack it. [Acceptance documentation](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/features/speculative_decoding/acceptance_metrics.md).

Keep these denominators explicit:

- Draft acceptance rate = accepted draft tokens / proposed draft tokens.
- Mean emitted length per verification step = 1 + accepted draft tokens / verification steps; this definition includes the bonus token.
- Proposed ≥ verified ≥ accepted. Grammar rejection and adaptive verification can separate the first two quantities.

Count actual tokens, not SSE messages. A speculative block can arrive as one burst. Save raw usage and counters, and report metrics as unavailable if the engine omits them; do not estimate acceptance from burst sizes. Compare speculation enabled and disabled at the same precision and workload. [Speculation overview](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/features/speculative_decoding/README.md).

## Profiling and kernel work

Use a broad timeline before an expensive deep kernel capture:

| Tool | Question it resolves | Practical limit |
| --- | --- | --- |
| [Nsight Systems](https://docs.nvidia.com/nsight-systems/UserGuide/index.html) | Host launch gaps, synchronization, streams, overlap and end-to-end scheduling | Capture a bounded steady-state interval; whole boot traces obscure the hot path. |
| [PyTorch Profiler](https://docs.pytorch.org/docs/stable/profiler.html) | Operator names, shapes, stacks and allocation attribution | Rich recording adds overhead; confirm CUDA worker events exist. |
| [Nsight Compute](https://docs.nvidia.com/nsight-compute/ProfilingGuide/) | Bandwidth, tensor-core utilization, occupancy, stalls and roofline evidence for selected kernels | Replay and instrumentation alter execution; do not treat surrounding host timing as clean serving throughput. |
| [BBuf trace analysis](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS/blob/ecfadca7e60a26105c72dfa384b4617c7d26ba44/skills/llm-torch-profiler-analysis/SKILL.md) | Kernel-to-source attribution, overlap opportunities and fusion candidates | A short eager trace may establish mapping, but warmed graph traces provide production timing. |

For vLLM, the inspected [profiler guide](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/contributing/profiling.md) uses launch-time `--profiler-config`, then start/stop profiling controls. Current source supports optional session fields; older versions differ. Set a unique output directory/prefix, use a bounded window and explicitly finish the session. For SGLang, the inspected [guide](https://github.com/sgl-project/sglang/blob/045c9fbb6e58155086205ec004153b0a0a78d324/docs/docs/developer_guide/benchmark_and_profiling.mdx) requires an admin key for profiling endpoints; normal API authentication is not necessarily sufficient. Inspect the deployed endpoint contract before issuing control requests.

After a trace identifies a bottleneck, read the caller and kernel at the same revision. Record shape, layout, dtype, scale format, stride, alignment, attention mask/window, graph mode and batch/context range. A kernel can exist in a dependency without the engine ever selecting it. [NVFP4 dispatch](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/vllm/model_executor/kernels/linear/nvfp4/flashinfer.py), [FlashInfer GEMM source](https://github.com/flashinfer-ai/flashinfer/blob/7cbe547cbb2eeab8c1c5ccf44bf247ac7ab4d8ed/flashinfer/gemm/__init__.py).

Choose kernel work by likely end-to-end gain. If an operation occupies fraction `f` of total time and is accelerated by factor `s`, the ideal overall speedup is `1 / (1 - f + f/s)`, before integration overhead. A 2× kernel responsible for 10% of runtime has at most about 1.053× overall benefit. This arithmetic helps reject expensive distractions.

The [NVIDIA casebook](https://github.com/NVIDIA/TensorRT-LLM/blob/2c5daa2924338200b8cbd0170f33d151c5e949a8/.claude/skills/perf-optimization-casebook/SKILL.md) organizes prior approaches by bottleneck and applicability, and [performance analysis](https://github.com/NVIDIA/TensorRT-LLM/blob/2c5daa2924338200b8cbd0170f33d151c5e949a8/.claude/skills/perf-analysis/SKILL.md) supplies the classification workflow. Search whole case bodies before narrowing by tags. Check accuracy risk, producer/consumer layouts, graph capture, and rollback conditions. Ripple is dense; MoE-specific routing, expert parallelism and grouped-expert results do not directly describe its MLPs. For example, the [FlashInfer SM120 decode note](https://github.com/flashinfer-ai/flashinfer/blob/7cbe547cbb2eeab8c1c5ccf44bf247ac7ab4d8ed/docs/sm120_w4a16_decode.md) is explicitly a bounded small-expert W4A16 MoE result, not a Ripple throughput result.

### Kernel implementation and validation loop

1. Extract a representative operator with real shapes and a current production baseline.
2. Write one hypothesis about time, memory traffic or launch cost.
3. Reuse an eligible library implementation before introducing new code.
4. Check numerical outputs against an independent reference across supported shapes, including boundary lengths, noncontiguous inputs where permitted, masking, extremes, and repeated graph replay.
5. Use memory/race diagnostics where relevant; keep correctness and performance runs distinct.
6. Warm up, time baseline and candidate under matched conditions, retain raw samples and controls.
7. Integrate with a guarded fallback, prove dispatch, and repeat the end-to-end workload and quality checks.

This combines the task contract and promotion structure in [KDA](https://github.com/NVlabs/kda/blob/acdd79343c5e9d0c7cb96289f26fd3f1051ce785/docs/agent-flow.md), the production-shape discipline in [KDA-Pilot](https://github.com/BBuf/KDA-Pilot/blob/bac966ba09fe22f6220ff527c7c3555e539d5fe6/llm/README.md), and the coverage planning in [kernel-skills](https://github.com/tensormux/kernel-skills/blob/7b7337a123f8711aa8e3d0452351d8fd30dde4b7/skills/patterns/write-kernel-test-plan/SKILL.md). [KernelBench](https://github.com/ScalingIntelligence/KernelBench/blob/423217d9fda91e0c2d67e4a43bf62f96f6d104f1/README.md) tests generated kernels against reference operations; [FlashInfer-Bench](https://github.com/flashinfer-ai/flashinfer-bench/blob/15618a67e8d7b7f49ca61b5ba3b9f26a876d0bee/README.md) provides inference-oriented definitions/workloads and trace schema. Neither replaces actual serving validation. [Compute Sanitizer](https://docs.nvidia.com/compute-sanitizer/ComputeSanitizer/index.html) is a diagnostic reference for GPU correctness.

### Autotuning and experiment search

[Triton autotune](https://triton-lang.org/main/python-api/generated/triton.autotune.html) searches configurations when its key changes. Include all performance-relevant shape/format distinctions in the tuning strategy; constrain legal configurations before measuring them. Repeated candidate execution can corrupt in-place inputs unless reset/restoration is handled. Preserve the best-known configuration as a control and measure the chosen kernel after tuning.

[TileGym](https://github.com/NVIDIA/TileGym/blob/e5f28379af8036e711dee42af929a04837509703/skills/tilegym-cutile-autotuning/SKILL.md) provides the corresponding CuTile pattern: tune once, cache the configuration and tuned kernel object, and launch directly. Keep a small architecture-qualified search space. Its repository's local stopping advice is not a substitute for this goal's independent end-to-end confirmation.

Use [Ray Tune](https://docs.ray.io/en/latest/tune/tutorials/tune-resources.html) only if orchestration complexity warrants it; explicitly allocate resources and avoid overlapping GPU trials. [Optuna](https://optuna.readthedocs.io/en/stable/tutorial/20_recipes/002_multi_objective.html) can retain a Pareto frontier for competing latency and throughput objectives. Here, memory, feature support and correctness are feasibility constraints, not scores that can be traded away for speed. A small explicit candidate list is usually easier to audit before adding a search framework.

## Revisit and extend the evidence

1. Read `../OPTIMIZATION-GOAL.md`, then the current measured results. This guide is a source map, not live deployment state.
2. Find the relevant topic in `SOURCE-INDEX.md` or the aliases in `sources.json`.
3. Open the immutable source first. Read caller, implementation and nearest validation together.
4. Compare the deployed version to that revision; only then inspect newer upstream changes. Record commit/PR status and avoid assuming a merged fix is in a released wheel.
5. Record the proposed change, eligibility, evidence, validation command and expected practical effect in the experiment ledger.
6. Retain failed trials and rejected hypotheses with reasons. Update the source map when a path moves or a newer verified implementation supersedes a claim.

Reference snapshots are retained under `work/research/` and `work/reference-build/snapshots/`, with per-file SHA-256 hashes in the machine index. Do not redistribute whole upstream repositories as new authorship; cite and preserve their licenses when copying code. No repository in this guide was installed or activated merely to produce this reference.

The most important unresolved questions are runtime questions: whether the full required vLLM tuple loads on the actual SM120 build, whether FP8 KV preserves required quality, whether two near-128K requests stay under the measured ceiling, and whether DFlash2 improves successful task speed across the required output modes. Answer them with the goal's tests, not by adding more generic recommendations.

