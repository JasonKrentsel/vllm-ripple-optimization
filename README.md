# Ripple inference experiments

Reproducible deployment and benchmark history for one RTX PRO 6000 Blackwell SM120 GPU. Target: RedHatAI/Ripple-65B-Preview-NVFP4, FP8 target KV, speculative decoding, structured output, tool calls, streaming, and at least two concurrent independent 131072-token contexts under 70,000,000,000 bytes of GPU memory.

Status at 2026-11-16 22:57 UTC: baseline measurements and controlled optimization are active. **Output tokens per second is the objective. Memory is a pass/fail constraint, not a score.** The current priority is sustained, naturally generated reasoning: measure only the reasoning block, and compare speculation on/off with identical prompts.

| Experiment | Evidence | Disposition |
|---|---|---|
| vLLM004 | Real feature/tool tests, two near128K simultaneous requests, 10/12 small agentic tuning tasks, sampled whole-GPU peak68,416,176,128 bytes | Preserved feasibility baseline; matched v2 speed and no-speculation controls pending |
| SGLang002 | Core features and explicit reasoning+JSON passed; one concurrent long request aborted at logical KV allocation gate | Rejected capacity configuration; preserved raw evidence |
| SGLang003 | CUDA graphs active, both long requests completed2048 output tokens with33.0s decode overlap, 11/12 agentic c1 tasks; observed peak under68.73GB so far | Current candidate; strict retraction-counter audit and further workload validation pending |

No engine winner or speculative speedup has been established. Short replies and tool bursts are inadequate for sustained decode claims. The small agentic task suite is not a broad quality benchmark. SGLang and vLLM currently differ in draft KV precision/window and dependency stacks; comparisons describe complete configurations, not an isolated engine implementation effect.

The user's earlier server is not the reference deployment. A new pinned nightly baseline will be measured here, then retained alongside candidate configurations. Each accepted or rejected experiment records source/build pins and a Git commit. Mutable tags such as `nightly` are discovery inputs only; reproducible environments use immutable wheel URLs, dependency hashes, image digests and model revisions.

Rebuilding requires the supported NVIDIA driver/hardware and access to the recorded model/package/container artifacts or an archived mirror. Code and lockfiles alone do not guarantee that upstream binaries remain available forever. Large weights, wheels, secrets and raw profiler traces are excluded from Git; manifests and compact measured results belong in Git.
