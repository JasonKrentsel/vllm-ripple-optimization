# Deploy Ripple on one RTX PRO 5000 Blackwell 72 GB

Use the **72 GB variant**, not the 48 GB card with a similar name. NVIDIA lists both on its [RTX PRO 5000 product page](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-5000/). This guide restores the measured final vLLM deployment and translates its absolute memory budget to the destination GPU. **Serving was tested on 96 GB SM120 cards; an actual 72 GB card has not been tested.** The launcher checks the destination, and the final feature/concurrency checks below determine whether that installation is ready.

The profiles both use Red Hat NVFP4 target weights, FP8 E4M3 target KV, DFlash2 with 15 proposed tokens, FP8 per-channel draft weights and native BF16 draft KV. They serve two requests with a **131,072-token total input-plus-output limit each**, normal tools and structured output. There are no core vLLM or CUDA kernel patches; the pinned Python reasoning-parser plugin is included.

| Profile | Choose for | Difference |
|---|---|---|
| `standard` | Single-request reasoning/code and the final028 reference | Batch token budget 1,024 |
| `fair` | Two long requests sharing the GPU | Exact027 scheduler settings: batch 2,048; long-prefill threshold 1,024 |

These are workload choices, not a universal speed ranking. The measured long C2 coding workload favored `fair`; answer grades and capped outputs remain visible in the evidence. The profiles have identical weights, precision, speculation and parsers. See the [final evidence](results/candidate-vllm-final-width15-028/) and [memory calculator](research/72gb-portability-v001/).

## Recommended: Docker Compose

On the Ubuntu host, install Docker Engine with Compose v2, the NVIDIA driver and the NVIDIA Container Toolkit, then run from this repository root:

```bash
docker compose up --build -d
```

For concurrent long-context serving, use `RIPPLE_PROFILE=fair docker compose up --build -d`. The default is `standard`. The Dockerfile restores the exact runtime/environment, and first startup downloads the pinned models to persistent volumes. No manual Python, environment or model installation is needed. See the [complete Compose guide](deployment/docker-v001/README.md) for API keys, volumes, profile changes and shutdown.

The sections below preserve the manual restore procedure for inspecting or operating the same runtime outside Compose. With Compose, use `docker compose exec vllm bash` to enter the running container; its immutable deployment tools are under `/opt/ripple/portable` and the historical runtime is at `/workspace/ripple-opt`.

## 1. Start the pinned Linux environment

On the Ubuntu host, install Docker, a compatible NVIDIA driver, and the [NVIDIA Container Toolkit configured for Docker](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html). Confirm `nvidia-smi` works on the host and Docker can access the GPU before proceeding. Use a dedicated single visible SM120 GPU and the recorded image below. The image is publicly distributed under Runpod’s name but runs as a normal Docker container: no Runpod account, API, or service is needed.

```text
runpod/pytorch@sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec
```

Allocate a 200 GB workspace for the recorded setup. Models, environment, generated caches and logs need persistent storage across container removal or host restarts. There is no independently established minimum host-RAM requirement here. The recorded pinned-image environment provided Python 3.12.3 and CUDA 13.2 compiler tools at `/usr/local/cuda/bin`; the launcher verifies them. Do not substitute a runtime-only CUDA image. CUDA `nvcc`/`ptxas`, Ninja and a C++ compiler are needed for cold kernel compilation. The tested host drivers were 595.91.07 and 595.112.07; the host driver is not part of the Python lock.

On the Ubuntu host, create a persistent workspace and use **host networking**:

```bash
sudo mkdir -p /srv/ripple-workspace
docker run -d --name ripple-72gb --gpus '"device=0"' --network host \
  --ipc=host -v /srv/ripple-workspace:/workspace \
  --entrypoint /bin/bash \
  runpod/pytorch@sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec \
  -lc 'sleep infinity'
docker exec -it ripple-72gb bash
```

The API binds container loopback. A plain `-p 8000:8000` mapping does not expose that loopback listener. Keep it private: development/cache-management routes are enabled and are not all API-key protected.

## 2. Restore exact source, environment and models

Run inside the container as the workspace owner. The private clone requires your existing GitHub authentication. No credential values belong in the repository or command arguments. Start with `/workspace/ripple-opt` absent; the materializer refuses existing directories instead of overwriting them.

```bash
set -euo pipefail
cd /workspace
git clone --branch main --single-branch \
  https://github.com/JasonKrentsel/vllm-ripple-optimization.git ripple-source
SOURCE=/workspace/ripple-source/ripple-inference
ROOT=/workspace/ripple-opt
BOOTPY=/usr/bin/python3.12
"$BOOTPY" -c 'import sys; assert sys.version_info[:3] == (3,12,3), sys.version'

# Pin the bootstrap version; skip installation if this exact uv is already present.
curl -LsSf https://astral.sh/uv/0.13.4/install.sh -o /workspace/uv-0.13.4-install.sh
UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh /workspace/uv-0.13.4-install.sh
uv --version
"$BOOTPY" -c 'import subprocess; assert subprocess.check_output(["uv","--version"],text=True).split()[:2] == ["uv","0.13.4"]'

EPOCH="$SOURCE/results/candidate-vllm-final-width15-028/inputs-manifest.json"
"$BOOTPY" "$SOURCE/reproducibility/materialize-inputs-v001/materialize_run_inputs.py" \
  --manifest "$EPOCH" --verify-only
"$BOOTPY" "$SOURCE/reproducibility/materialize-inputs-v001/materialize_run_inputs.py" \
  --manifest "$EPOCH" --destination "$ROOT"

"$BOOTPY" "$SOURCE/scripts/rebuild_environment.py" \
  --lock "$ROOT/environment/vllm-cu132-2deea9af9/requirements.lock" \
  --environment "$ROOT/venvs/vllm-offline-check-001" --python "$BOOTPY"
PY="$ROOT/venvs/vllm-offline-check-001/bin/python"
"$PY" "$SOURCE/scripts/restore_models.py" \
  --manifest "$ROOT/models.lock.json" --models-root /workspace/models
```

The [official uv installer](https://docs.astral.sh/uv/getting-started/installation/) supports a version in its URL. This bootstrap path downloads the specified release; the separately archived original Linux uv binary has SHA-256 `de77a01a86452cc465a734257b5a2073d41115d1b8bbfe84ac636af53851b499` if restoring that exact bootstrap artifact instead.

The materializer verifies all **319 runtime files** against the final028 snapshot SHA `ee72dc09c1a56de39bcdd6d153c602d80cfd27aca0a4d1ed5eedff7f8ebb8530`. The hash-locked environment contains **199 packages**, including vLLM commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`, Torch 2.14.0+cu132, Triton 3.8.0 and FlashInfer 0.7.4. The model restorer downloads and verifies **19 files**, including target revision `b23d6f294102d2266a77f166bd0a35574579810b` and draft revision `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`.

Do not resolve newer dependencies if a nightly wheel disappears. Restore the separately saved wheel archive using the [offline restore procedure](environment/wheel-archive-candidate/OFFLINE-ENVIRONMENT-CHECK.md), at the same venv path above. Wheels and model weights are intentionally outside Git. The prior offline proof used library offline controls and fresh caches, not OS network isolation; image layers and host drivers remain external dependencies.

## 3. Launch one profile

After restoration, this is the launch command. Pick one profile and a new run ID:

```bash
RUN_ID=rtx5000-72gb-fair-001
"$PY" "$SOURCE/deployment/rtx5000-72gb-v001/launch.py" \
  --profile fair --run-id "$RUN_ID"
```

Use `--profile standard` for the reference scheduler. The launcher rechecks the source files, exact package metadata, model hashes and compiler tools. A short-lived CUDA child measures the actual CUDA total, exits, and a separate NVML child confirms that the GPU is idle before the CUDA-free guard starts. One GPU, SM120, enough physical/free memory and an unused port 8000 are required.

The utilization fraction is calculated to preserve **66,794,182,411 bytes of vLLM sizing budget**; it is never copied as `.655` from a 96 GB card. This is not a hard CUDA allocation quota. The persistent guard samples whole-device committed memory against **70,000,000,000 bytes**; successful smoke evidence must stay strictly below that limit. Driver/JIT/non-Torch allocations can vary on the destination. A measured overrun or failed capacity check means the deployment has not qualified; do not suppress the guard or increase the limit.

The launcher waits for the owned guard to remain live and the authenticated model endpoint to answer. The cold-start allowance is 3,600 seconds, an explicit operational change from028; prior 96 GB cold startup took about 987 seconds. There is **no serving runtime expiry**. The detached guard/server survive an SSH disconnect, but are not an OS reboot service or an automatic restart loop. Logs and the exact generated config, hashes and GPU inventory are under `deployments/$RUN_ID` and `runs/$RUN_ID`.

Optional `--prepare-only` performs the checks and writes a fresh config without starting a server. It consumes that run ID. Use a **different new ID** for a subsequent normal launch; do not rerun the same ID. Preserve the generated caches between normal restarts.

## 4. Verify features and two full-context requests

Run these while the service is otherwise idle. They use the frozen feature/capacity harness, not an agentic speed benchmark. Keep the same shell variables, or restore `SOURCE`, `ROOT`, `PY` and the launcher's printed `RUN_ID` first.

```bash
RUN="$ROOT/runs/$RUN_ID"
AUTH=("$PY" "$ROOT/run_authenticated.py" "$PY")
COMMON=(--engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --memory-limit-bytes 70000000000)
"${AUTH[@]}" "$ROOT/bench-v3-r2/ripple_bench.py" smoke "${COMMON[@]}" \
  --output "$RUN/smoke" --max-tokens 2048 --timeout 300 \
  || printf '%s\n' 'Review saved smoke results: distinguish protocol failure from answer grade.'
"$PY" -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])),indent=2))' "$RUN/smoke/summary.json"
"${AUTH[@]}" "$ROOT/reset_owned_prefix.py" "$RUN_ID" --label capacity2048
"${AUTH[@]}" "$ROOT/bench-v3-r2/ripple_bench.py" capacity "${COMMON[@]}" \
  --output "$RUN/capacity" --max-tokens 2048 --timeout 1800 \
  --concurrency 2 --context-tokens 131072
"$PY" "$ROOT/bench-v3-r2/capacity_evidence.py" "$RUN/capacity"
"$PY" - "$RUN/capacity" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
report = json.loads((p / 'capacity-evidence.json').read_text())
assert report['strict_sampled_overlap_gate_pass'] is True, report
assert report['no_observed_preemptions'] is True, report
summary = json.loads((p / 'summary.json').read_text())
assert summary['pass'] is True
state = json.loads((p.parent / 'state.json').read_text())
assert state['phase'] == 'ready'
assert state['sampled_peak_gpu_memory_bytes'] < 70000000000
print('Strict dual-context and sampled memory checks passed; retain the evidence.')
PY
```

The frozen quick probe includes answer checks (for example, returning exactly `READY` and the arithmetic result). Preserve these grades as annotations. A wrong answer alone does not disqualify deployment; malformed tool calls, broken tool follow-up protocol, invalid constrained JSON, transport failures or a server error do. Review the saved per-request responses if its aggregate `pass` is false; do not treat that aggregate as an answer-independent feature verdict.

Capacity uses approximately 128,992 prompt tokens plus 2,048 output tokens per request. Forced output length is only for verifying simultaneous residency/overlap and zero observed preemptions; it is not an answer-quality test or a representative speed result. If a strict capacity, memory or protocol check fails, retain logs and config; the actual 72 GB destination is not yet validated.

Normal tool calling and JSON-schema structured outputs passed on the final 96 GB deployment. The optional explicit assistant-`<think>` prefill parser supports constrained JSON-schema output; **prefilled tool calling is unsupported**. Do not treat it as support for every regex/choice/grammar or bare `json_object` prefill mode. Normal tool calling uses the native path.

## 5. Connect and operate privately

On the Ubuntu host, connect directly to `http://127.0.0.1:8000/v1`. From another machine, tunnel to the Ubuntu host over SSH:

```bash
ssh -p SSH_PORT -N -L 18000:127.0.0.1:8000 USER@UBUNTU_HOST
```

Use OpenAI-compatible base URL `http://127.0.0.1:18000/v1`, model `ripple`, and the API key stored with mode 600 at `/workspace/ripple-opt/secrets/api.key`. Read it through your trusted SSH session or secret manager; do not commit or paste it into logs. The local test helper supplies it from the file without command-line disclosure. Keep all management routes behind this private connection.

To stop only this owned run, use the preserved ownership-checking helper:

```bash
"$PY" "$ROOT/stop_run.py" "$RUN_ID"
```

For another run, retain the evidence and use a fresh run ID with the launcher. If the host reboots, start the container again, then launch a fresh ID against the retained pinned files/caches. The Docker container and workspace on the Ubuntu host are independent of the benchmark pods.
