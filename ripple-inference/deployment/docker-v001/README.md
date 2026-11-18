# Run Ripple with Docker Compose

Use Linux x86-64, Docker Engine with Compose v2, and an NVIDIA driver and Container Toolkit that can run the pinned CUDA 13.2 image. The default configuration selects GPU index 0. Set `RIPPLE_GPU_ID` to another index or GPU UUID when needed.

From the repository root, run:

```bash
docker compose up --build -d
docker compose logs -f vllm
```

The first build restores the pinned Python environment and runtime files. The first start downloads about 52 GB of target and draft weights at the pinned revisions and checks their hashes. Model files and generated kernel caches persist in Docker volumes. Allow about 200 GB for the deployment plus Docker build cache space.

Edit the `command:` list in the root `compose.yaml` as you would edit a regular `vllm serve` command. The defaults use two 131,072-token requests, a 2,048-token batch budget, a 1,024-token long-prefill threshold, FP8 target KV, and DFlash with 15 speculative tokens. To apply argument changes, run `docker compose up -d` again.

`--gpu-memory-utilization=0.864` is the sizing fraction for a GPU with approximately 72 GiB visible to CUDA. Edit it directly when needed. vLLM handles memory allocation and Docker manages the server process. The fair-prefill benchmark results were collected on 96 GB hardware.

The API listens on `http://127.0.0.1:8000/v1` on the Docker host and serves the model as `ripple`. Set `VLLM_API_KEY` in your environment or local `.env` if you want vLLM bearer-token authentication. Use an SSH tunnel for remote access to the default loopback address.

Once the server is up, verify the endpoint with `curl --fail http://127.0.0.1:8000/v1/models`. Include your bearer token if you configured one. To stop the service and keep its model and cache volumes, run `docker compose down`.

The [archived validation](validation.json) records the earlier guarded Compose launcher and its source hashes at commit `25abc5e146`.
