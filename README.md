# Ripple NVFP4 inference: pinned vLLM deployment

Run Ripple on an x86-64 Ubuntu machine with Docker and a supported NVIDIA GPU. The root `compose.yaml` exposes the vLLM arguments and defaults to fair prefill for two concurrent long-context requests. [Compose configuration](compose.yaml)

## Deploy on a new computer

### 1. Prepare the Ubuntu host

- Install an NVIDIA driver that supports your GPU and the pinned CUDA 13.2 container. Check that `nvidia-smi` sees your GPU on the host. [NVIDIA driver installation](https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/)
- Install Docker Engine with Buildx and the Compose v2 plugin. [Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/#install-using-the-apt-repository)
- Install the NVIDIA Container Toolkit so Docker can pass the GPU through to the container. [NVIDIA Container Toolkit on Ubuntu](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html#with-apt-ubuntu-debian)
- Have Git and `curl` available, plus internet access to GitHub, the container registry, the Python package indexes, and Hugging Face. Allow about 200 GB of free space where Docker stores its images and volumes, plus room for the build cache.

Configure the NVIDIA runtime for a standard system Docker installation, then verify that both the host and a container see the GPU. [NVIDIA Docker configuration](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html#configuring-docker)

```bash
nvidia-smi
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
docker compose version
docker run --rm --gpus all ubuntu:24.04 nvidia-smi
```

If your account requires `sudo` to use Docker, prepend it to the Docker commands throughout this guide.

### 2. Clone the private repository

Use a GitHub account with access to this repo. If Git can already authenticate over HTTPS, go straight to `git clone`. Otherwise, install the GitHub CLI and run the two authentication commands below. [GitHub CLI installation](https://github.com/cli/cli#installation) · [Configure Git credentials with `gh`](https://cli.github.com/manual/gh_auth_setup-git)

```bash
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
```

Clone `main`, then enter the directory containing `compose.yaml` and `Dockerfile`.

```bash
git clone --branch main --single-branch \
  https://github.com/JasonKrentsel/vllm-ripple-optimization.git
cd vllm-ripple-optimization
```

The default configuration uses **GPU 0** and binds the API to the host's loopback address on port **8000**. To choose a different GPU, copy `.env.example` to `.env` and set `RIPPLE_GPU_ID` to its index or UUID from `nvidia-smi -L`. You can also set `VLLM_API_KEY` in that local `.env` file to enable bearer-token authentication. Leave the defaults for a first run on a single-GPU host.

### 3. Build, start, and follow the logs

```bash
docker compose config --quiet
docker compose up --build -d
docker compose logs -f vllm
```

The build prepares the container image with the pinned Python environment, vLLM wheel, and runtime files. On first start, the entrypoint downloads and hash-checks about **52 GB** of target and draft weights, then vLLM compiles GPU kernels. A cold start can take tens of minutes. Wait for `Application startup complete` in the logs. Pressing Ctrl+C in the log viewer leaves the detached server running. Docker stores the weights and kernel caches in the named `models` and `kernel-cache` volumes for later starts.

### 4. Verify and connect to vLLM

Run these from the deployment machine. The first request lists the served models and the second asks `ripple` to generate a short reply.

```bash
curl -fsS http://127.0.0.1:8000/v1/models

curl -fsS http://127.0.0.1:8000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"ripple","messages":[{"role":"user","content":"Reply with exactly READY."}],"max_tokens":128}'
```

If you configured `VLLM_API_KEY`, send it in the `Authorization: Bearer <key>` header on both requests. In an OpenAI-compatible client, set the base URL to `http://127.0.0.1:8000/v1` and the model to `ripple`. From another computer, open an SSH tunnel to the Ubuntu host and use that same base URL locally.

```bash
ssh -N -L 8000:127.0.0.1:8000 user@deployment-host
```

### Docker Compose commands explained

Run these from the cloned repository root. [Docker Compose `up`](https://docs.docker.com/reference/cli/docker/compose/up/) · [Docker Compose `down`](https://docs.docker.com/reference/cli/docker/compose/down/)

| Command | What it does |
|---|---|
| `docker compose config --quiet` | Validates the Compose file and variable substitutions. |
| `docker compose up --build -d` | Builds the image using the root `Dockerfile`, then creates or updates the `vllm` service. `-d` runs it in the background. Use this for the first deploy or after pulling Dockerfile or runtime changes. |
| `docker compose logs -f vllm` | Shows the service logs and follows new output. Use `--tail=100` to limit how much history you see. |
| `docker compose ps -a` | Shows whether the service is running or exited. If it exited, inspect `docker compose logs --tail=100 vllm` before retrying. |
| `docker compose up -d` | Starts the service or recreates it when its configuration changes. Use this after editing the `command:` list or GPU selection. Model and cache volumes are reused. |
| `docker compose stop vllm` | Stops the service and keeps its container and volumes. `docker compose start vllm` starts that same container again. |
| `docker compose down` | Stops and removes the service container. It keeps the image and the named model and cache volumes. |

To update a checkout, run `git pull --ff-only` and then `docker compose up --build -d`. To tune vLLM, edit `command:` in the root `compose.yaml` and run `docker compose up -d`. The `--gpu-memory-utilization=0.864` default is sized for roughly 72 GiB visible to CUDA. Use plain `docker compose down` to keep the downloads. Adding `-v` deletes both named volumes, so the next launch downloads the weights and rebuilds the kernel cache.

The fair-prefill launch and chat request passed on an RTX PRO 6000 96 GB in RunPod using the exact Compose arguments inside the pinned base image. Compose parsing was checked separately. The full Docker build and startup on the destination machine remain to be verified. [RunPod validation record](https://github.com/JasonKrentsel/vllm-ripple-optimization/pull/2)

The archived [run028](ripple-inference/configs/candidate-vllm-final-width15-028.json) passed streaming, JSON-schema output, tool execution, reasoning history, and two independent near-128K requests on a 96 GB SM120 card. Its sampled whole-device peak was 68,613,373,952 bytes. The direct Compose command uses vLLM's ordinary memory sizing.

## Configuration

| Setting | Compose default |
|---|---|
| Target | `RedHatAI/Ripple-65B-Preview-NVFP4@b23d6f294102d2266a77f166bd0a35574579810b` |
| Target format | Red Hat mixed NVFP4 MLP / FP8 attention projections, unchanged |
| Target KV | FP8 E4M3; supplied calibrated scales absent, recorded default1.0 |
| Drafter | `ricursiveAI/Ripple-65B-Preview-DFlash2@35609b3be3dd08a822b3ba1257c1ea5dd6f87632` |
| Speculation | DFlash width15, online `fp8_per_channel` draft weights |
| Draft attention / KV | Native attention / BF16 KV |
| Context / active requests |131072 total tokens per request /2 |
| Batched-token budget / long-prefill threshold |2048 / 1024 |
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

The [fair-prefill configuration](ripple-inference/configs/candidate-vllm-width15-prefillfair-027.json) changes the batch budget to2048 and long-prefill threshold to1024. It improves concurrent long-general output through better overlap, with a TTFT tradeoff and slower results on some single-stream coding/reasoning cases. Both benchmark configurations used a fixed scheduler for the whole run. Natural output lengths differ; these are finite workload measurements, not universal kernel speedups or RTX5000 performance estimates.

The [all-output speed view](ripple-inference/research/all-output-speed-v001/README.md) follows the latest answer-grade-as-annotation policy and retains capped-output labels. Read the full same-pod [width7→15 comparison](ripple-inference/research/context-pair-b005-b006-v001/README.md) and [standard→fair-prefill comparison](ripple-inference/research/context-pair-a026-a027-v001/README.md). All failures, capped outputs, raw streams and evaluator revisions are retained.

## Reproduction and operation

The [final028 checkpoint](ripple-inference/results/candidate-vllm-final-width15-028/DEPLOYMENT-CHECKPOINT.md) contains a complete319-file input epoch. Its manifest SHA256 is `445bc3df2321643b648d265cfb0b7fde7539bec70a86fe3e2da54b16f77cd626`; archive SHA256 is `ee72dc09c1a56de39bcdd6d153c602d80cfd27aca0a4d1ed5eedff7f8ebb8530`. All six nested source manifests closed and restored byte-for-byte. Use this epoch for the final deployment; older baseline archives remain historical references.

The [manual reproduction guide](ripple-inference/DEPLOY-RTX5000-72GB.md) covers the historical guarded launch and its feature and capacity checks. The preserved engine sizing budget is66,794,182,411 bytes. The [audited calculation](ripple-inference/research/72gb-portability-v001/README.md) retains the extensible KV allocator; explicit KV-byte/block overrides change that tested path. The100ms whole-device guard is sampled protection, not a hardware allocation limit.

Weights, image layers, host driver, CUDA build tools and wheel archives remain required external artifacts. The repository pins them; it does not contain all those large bytes. Cold rebuild014 passed on the recorded96GB hardware. Generated caches are optional, hardware/path-dependent speedups rather than portable guarantees.

Deployment files and evidence live under `ripple-inference/`: `configs/`, `scripts/`, `environment/`, `results/`, `plugins/`, `research/`, and `reproducibility/`. This is a private independent vLLM derivative, with preserved upstream source and immutable experimental history. GitHub Actions remain disabled. See [RIPPLE-WORKFLOW.md](RIPPLE-WORKFLOW.md) for branch/checkpoint rules.
