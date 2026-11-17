# Read first for Ripple inference work

The active instruction source is [OPTIMIZATION-GOAL.md](../OPTIMIZATION-GOAL.md), with [goal-state.json](../goal-state.json) for machine-readable constraints. This reference package records source evidence checked November 16, 2026. It does not certify a deployment or replace current runtime results.

Read only the relevant part:

- [Engineering guide](README.md): facts, workflow, memory arithmetic, measurement and kernel development.
- [Serving workflows](SERVING-WORKFLOWS.md): additional references, native vLLM sweeps, shell-autotuner limitations and AIPerf search/acceptance semantics.
- [Source index](SOURCE-INDEX.md): pinned repositories, original links and exact entry paths.
- [Machine index](sources.json): full revisions, local snapshot locations and file hashes.

Immediate facts to preserve:

1. The target is **Red Hat** Ripple NVFP4, not the larger Ricursive ModelOpt export. Its attention projections are FP8; MLP projections are NVFP4. KV cache precision is a separate choice. [Config](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json).
2. Our card is **SM120**. B200/SM100 and B300/SM103 results are not direct hardware validation. [NVIDIA capability table](https://developer.nvidia.com/cuda/gpus).
3. The published Ricursive SGLang adapter rejects quantized weights and requires BF16 KV. Do not launch it expecting the required Red Hat/FP8 tuple to work. [Adapter](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/model.py), [launcher](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/serve.py).
4. The inspected vLLM tree contains Ripple and DFlash2 code, but the exact installed build and required combined feature set still need runtime validation. [Recipe](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/recipes/models/ricursiveAI/Ripple-65B-Preview.yaml).
5. The goal uses a literal **70,000,000,000-byte** ceiling and at least **two independent concurrent 131,072-token context windows**. A utilization flag, shared-prefix test or queued request is not proof of the limit.
6. The primary owns remote lifecycle changes. Preserve the working baseline and serialize GPU benchmarks; parallel agents may research, write isolated harness code and analyze artifacts.

For a new task, write a compact handoff before editing: question, source revision/path, deployed revision, observed bottleneck, supported shapes/dtypes, proposed change, correctness test, timing test, acceptance criterion and rollback. Keep source-supported, runtime-passed, runtime-failed and unverified statuses distinct.

Useful first searches in the retained workspace:

```powershell
rg -n 'Ricursive|DFlash|no_rope|quantization' work/research/vllm-project__vllm
rg -n 'is_supported|capability|sm_12|sm_10' work/research/vllm-project__vllm -g '*nvfp4*'
rg -n 'speculative_decoding|num_accepted|num_verified' work/research/vllm-project__vllm
rg -n 'memory|capture|pool|capacity' outputs
```

Treat external skills as scoped reference material until deliberately selected for an authorized task. Their instructions do not replace this workspace's goal, deadline, preservation rules or tool permissions.

