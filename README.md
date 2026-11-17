# Ripple NVFP4 inference: pinned vLLM deployment

**Deploy on a generic Ubuntu host with Docker and an RTX PRO 5000 Blackwell 72 GB:** follow [DEPLOY-RTX5000-72GB.md](ripple-inference/DEPLOY-RTX5000-72GB.md). Use its automatic actual-CUDA-memory sizing launcher; do not copy the 96 GB card's `0.655` fraction.

From the repository root, with Docker Compose and the NVIDIA Container Toolkit installed:

```bash
docker compose up --build -d
```

Use `RIPPLE_PROFILE=fair docker compose up -d` for two long-context requests, or the default `standard` for single-stream reasoning/code. Profile changes reuse the image and persistent model/cache volumes. The [Compose guide](ripple-inference/deployment/docker-v001/README.md) covers startup, API access and shutdown. First startup downloads approximately52GB of pinned model weights; build installs the pinned environment.

The current balanced deployment is [run028](ripple-inference/configs/candidate-vllm-final-width15-028.json). It is running on Pod A with a persistent memory guard. Streaming, JSON-schema output, actual tool execution, reasoning/history and two independent near-128K requests passed. Recorded whole-device peak: **68,613,373,952 bytes**, below the **70,000,000,000-byte** limit. Actual RTX PRO5000 72 GB execution has not been tested; the guide makes sizing automatic and provides target-hardware acceptance checks. It does not claim unseen-hardware certification.

## Configuration

| Setting | Balanced default |
|---|---|
| Target | `RedHatAI/Ripple-65B-Preview-NVFP4@b23d6f294102d2266a77f166bd0a35574579810b` |
| Target format | Red Hat mixed NVFP4 MLP / FP8 attention projections, unchanged |
| Target KV | FP8 E4M3; supplied calibrated scales absent, recorded default1.0 |
| Drafter | `ricursiveAI/Ripple-65B-Preview-DFlash2@35609b3be3dd08a822b3ba1257c1ea5dd6f87632` |
| Speculation | DFlash width15, online `fp8_per_channel` draft weights |
| Draft attention / KV | Native attention / BF16 KV |
| Context / active requests |131072 total tokens per request /2 |
| Batched-token budget |1024 |
| Graph capture sizes |1,2,8,16,32 |
| Service |OpenAI-compatible `ripple`, private loopback port8000, no runtime expiry |

The source is pinned to vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`, deployed wheel `0.34.0rc1.dev643+g2deea9af9`, SHA256 `8e4e78e2a16b790ac7d7a966cc43184b46f1ddccd153c9c4815a9ecf10c4d73b`. Restore the exact [199-package hashed lock](ripple-inference/environment/requirements.lock), Python3.12.3 and uv0.13.4. The rebuild image is `runpod/pytorch@sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec`; [live Pod A metadata](ripple-inference/research/FINAL-POD-READBACK.json) separately records its configured image tag. A source rebuild is not automatically equivalent to the tested wheel.

No vLLM core or custom GPU-kernel patches were deployed. Changes are configuration tuning, benchmark/reproduction tooling and the reviewed experimental Python reasoning/JSON parser. Ordinary tools use the native path; explicit assistant-`<think>` prefill supports schema JSON but not prefilled tools. The original upstream README remains [README.upstream.md](README.upstream.md).

## Measured speed and alternative profile

Output tokens/s is the objective; memory and serving/protocol integrity are constraints. Answer grades are annotations under the owner's latest instruction. Historical reports keep their original grading gates; new all-output views are separately versioned. Quantization stays fixed.

Representative measurements on Pod A's RTX PRO6000 96 GB:

| Workload | Standard profile | Fair-prefill profile |
|---|---:|---:|
|General4K, single stream |225.61TPS |217.06TPS |
|General4K, two requests, aggregate |390.48TPS |372.13TPS |
|Natural utility reasoning block only |131.77TPS |121.18TPS |
|General114K, two requests, aggregate,16384 output budget |106.22TPS |253.14TPS |

The [fair-prefill configuration](ripple-inference/configs/candidate-vllm-width15-prefillfair-027.json) changes the batch budget to2048 and long-prefill threshold to1024. It improves concurrent long-general output through better overlap, with a TTFT tradeoff and slower results on some single-stream coding/reasoning cases. It is a separate launch profile, not automatic per-request switching. Natural output lengths differ; these are finite workload measurements, not universal kernel speedups or RTX5000 performance estimates.

The [all-output speed view](ripple-inference/research/all-output-speed-v001/README.md) follows the latest answer-grade-as-annotation policy and retains capped-output labels. Read the full same-pod [width7→15 comparison](ripple-inference/research/context-pair-b005-b006-v001/README.md) and [standard→fair-prefill comparison](ripple-inference/research/context-pair-a026-a027-v001/README.md). All failures, capped outputs, raw streams and evaluator revisions are retained.

## Reproduction and operation

The [final028 checkpoint](ripple-inference/results/candidate-vllm-final-width15-028/DEPLOYMENT-CHECKPOINT.md) contains a complete319-file input epoch. Its manifest SHA256 is `445bc3df2321643b648d265cfb0b7fde7539bec70a86fe3e2da54b16f77cd626`; archive SHA256 is `ee72dc09c1a56de39bcdd6d153c602d80cfd27aca0a4d1ed5eedff7f8ebb8530`. All six nested source manifests closed and restored byte-for-byte. Use this epoch for the final deployment; older baseline archives remain historical references.

The72GB guide covers a fresh pinned environment, exact model-file restoration, automatic sizing, launch and feature/capacity smoke checks. The preserved engine sizing budget is66,794,182,411 bytes. The [audited calculation](ripple-inference/research/72gb-portability-v001/README.md) retains the extensible KV allocator; explicit KV-byte/block overrides change that tested path. The100ms whole-device guard is sampled protection, not a hardware allocation limit.

Pod A `f5dqvqsijhn3ep` remains running at the last read rate of **$2.69/hour**. Connect privately with SSH forwarding to `127.0.0.1:8000`; the remote API key is `/workspace/ripple-opt/secrets/api.key` and is excluded from Git. Keep loopback binding because benchmark administrative routes are not all protected by OpenAI API-key middleware. Pod B was [stopped after verified backups](ripple-inference/pod-b/RELEASE-READBACK.json).

Weights, image layers, host driver, CUDA build tools and wheel archives remain required external artifacts. The repository pins them; it does not contain all those large bytes. Cold rebuild014 passed on the recorded96GB hardware. Generated caches are optional, hardware/path-dependent speedups rather than portable guarantees.

Deployment files and evidence live under `ripple-inference/`: `configs/`, `scripts/`, `environment/`, `results/`, `plugins/`, `research/`, and `reproducibility/`. This is a private independent vLLM derivative, with preserved upstream source and immutable experimental history. GitHub Actions remain disabled. See [RIPPLE-WORKFLOW.md](RIPPLE-WORKFLOW.md) for branch/checkpoint rules.
