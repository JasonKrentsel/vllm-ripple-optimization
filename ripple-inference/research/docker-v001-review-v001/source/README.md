# Ubuntu Docker Compose deployment

The Ubuntu host needs Docker Engine with Compose v2, an NVIDIA driver supporting the pinned CUDA13.2 runtime, and the [NVIDIA Container Toolkit configured for Docker](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html). Use the RTX PRO5000 Blackwell **72GB** variant or the tested96GB SM120 card, with one GPU dedicated to this service. Actual72GB execution remains untested.

From the repository root:

```bash
docker compose up --build -d
docker compose logs -f vllm
```

Or build explicitly first:

```bash
docker build -t ripple-vllm:local .
docker compose up -d
```

The build restores the pinned Python3.12.3 / uv0.13.4 /199-package environment and the exact319-file runtime snapshot. It requires internet access to the pinned image and wheel registries; model weights are downloaded at first startup, not embedded in the image. No GPU is needed to build. The base image is distributed under Runpod's name but requires no Runpod account or infrastructure.

First startup downloads and SHA256-verifies approximately52GB of target/draft weights, verifies the environment and source pins, measures the actual GPU memory in a separate exiting process, and starts the existing70,000,000,000-byte guard. Cold kernel compilation can take15minutes or longer. Later starts reuse persistent models and kernel caches and verify their inputs. Allow at least200GB for the deployment plus space for Docker image layers/build cache. A missing historical wheel or failed hash stops the build rather than resolving a replacement.

## Profiles

The default is `standard`, for single-stream reasoning and coding. To select `fair` for concurrent long-context output:

```bash
RIPPLE_PROFILE=fair docker compose up -d
```

Compose recreates the service when this environment value changes. No rebuild or model redownload is needed. Use `RIPPLE_PROFILE=standard docker compose up -d` to switch back. For a persistent choice, copy `.env.example` to `.env` and edit it. `RIPPLE_GPU_ID` selects the host GPU index or UUID; default0. These [Compose GPU reservations](https://docs.docker.com/compose/how-tos/gpu-support/) expose one selected GPU.

Both profiles retain the Red Hat target, FP8 target KV, DFlash width15 with FP8 draft weights/BF16 draft KV,131072 total tokens per request, two active requests, and the same guard. `fair` changes only the batching budget1024→2048 and long-prefill threshold to1024. The actual-CUDA-total calculation preserves the tested66,794,182,411-byte engine-sizing budget on either GPU size. See [measured tradeoffs](../../research/context-pair-a026-a027-v001/README.md).

## API and health

On Ubuntu, host networking makes the private API available at `http://127.0.0.1:8000/v1`, model `ripple`. No public port is opened by the model. Retrieve the generated key through your local trusted terminal:

```bash
docker compose exec vllm cat /workspace/ripple-opt/secrets/api.key
docker compose ps
```

The key persists in the secrets volume. Supply it as the bearer API key to your OpenAI-compatible client. To connect remotely, SSH-forward the Ubuntu host's loopback port. Management/cache routes are not all authenticated, so keep the service on loopback.

The healthcheck uses authenticated `/v1/models`, live PIDs and the memory guard state; it generates no inference. It stays in startup state during first downloads/compilation, then becomes healthy after vLLM is ready. Readiness is distinct from the [one-time independent dual128K capacity check](../../DEPLOY-RTX5000-72GB.md#4-verify-features-and-two-full-context-requests) on the actual target card. No automatic benchmark runs during startup.

To run that guide's section4 checks inside the Compose container, first enter it
and initialize these variables (the section4 commands do not require `SOURCE`):

```bash
docker compose exec vllm bash
ROOT=/workspace/ripple-opt
PY="$ROOT/venvs/vllm-offline-check-001/bin/python"
RUN_ID=$("$PY" -c 'import json; print(json.load(open("/workspace/ripple-opt/deployments/current.json"))["run_id"])')
```

## Persistence and shutdown

```bash
docker compose down
docker compose up -d
```

Named volumes preserve models, kernel caches, API secrets, deployment configs and run evidence through container recreation. Source code and the virtualenv live in the image, so a stale volume cannot mask an image update. Each start creates a new run ID. `docker compose down -v` deletes the persistent volumes, including downloaded models and the API key.

The guard is the foreground process, and Docker stop signals reach its existing server/process-group cleanup. A shared-volume file lock prevents concurrent writers. Automatic restart is disabled so an OOM/preflight failure does not cause a crash loop; after fixing a failure or rebooting, use `docker compose up -d`. The container requires no SSH session to remain alive. Full vLLM logs are under the persisted `runs/<run-id>/server.log`; the current ID is recorded in `/workspace/ripple-opt/deployments/current.json`.

The70GB guard samples whole-device usage and is not an allocator-level hard limit. Required serving/capacity checks passed on the96GB card below70GB; target72GB hardware must still pass its own startup, capacity and memory checks. The repository's pinned inputs and CPU tests do not establish a successful Docker build or GPU run on a machine where Docker/GPU execution has not been performed.
