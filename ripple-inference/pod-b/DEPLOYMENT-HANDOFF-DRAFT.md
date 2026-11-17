# Deployment and rebuild handoff — draft

**Final profile selection and Pod A held-out validation are pending.** Root stopped Pod B after verifying its backups; Runpod readback was `EXITED`, with no mounts. B was stopped, not deleted. Do not reconnect or start another B server. The reference below is the existing width-15 profile, not a claim that a final deployment has been promoted.

Use [candidate 026](../configs/candidate-vllm-width15-persistent-026.json) as the provisional persistent launch reference; its recorded input epoch and [deployed-pin audit](../research/final-pins-review-v001/026-DEPLOYED-MANIFEST.json) govern exact bytes. These files were read from main commit `4b1808da2365f11e30973e102a195fa88b4cc8aa`. The same-pod B005/B006 evidence is separate from final Pod A validation.

| Setting | Reference profile |
|---|---|
| Target | Red Hat mixed NVFP4 MLP / FP8 attention checkpoint; no format conversion |
| Target KV | `fp8_e4m3` |
| Speculation | DFlash, width 15; online `fp8_per_channel` draft weights |
| Draft attention / KV | Native backend, `bfloat16` KV; no FP8 draft-KV patch |
| Context / active sequences | 131,072 total tokens per request / 2 |
| Prefill budget | 1,024 batched tokens |
| CUDA graph capture sizes | `[1,2,8,16,32]` |
| Caching | Prefix caching and hybrid KV manager enabled |
| Interface | OpenAI-compatible model alias `ripple`, private `127.0.0.1:8000` |
| Guard | Sampled whole-device ceiling 70,000,000,000 bytes; persistent runtime (`null`) in 026 |

Preserve the complete config `env`, including the pinned virtualenv `PATH`, cache locations and library offline controls. The measured 96 GB setting is `gpu_memory_utilization=0.655`; it is not a portable smaller-card fraction. Follow the [72GB budget guide](../research/72gb-portability-v001/README.md) and [CPU calculator](../research/72gb-portability-v001/calculate_utilization.py) using the destination's **actual CUDA total**. Their preserved sizing budget is 66,794,182,411 bytes. Leave explicit KV-byte/block overrides unset to retain the tested extensible allocator. Actual 72 GB capacity and speed remain untested, and the external sampled guard is not a hard allocation limit.

The immutable pins are:

- vLLM commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`, wheel SHA256 `8e4e78e2a16b790ac7d7a966cc43184b46f1ddccd153c9c4815a9ecf10c4d73b`.
- Target `RedHatAI/Ripple-65B-Preview-NVFP4`, revision `b23d6f294102d2266a77f166bd0a35574579810b`.
- Draft `ricursiveAI/Ripple-65B-Preview-DFlash2`, revision `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`.
- Image `runpod/pytorch@sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec`; Linux x86_64, Python 3.12.3, uv 0.13.4, Torch 2.14.0+cu132, Triton 3.8.0, FlashInfer 0.7.4. Use all 199 hashed dependency pins in [requirements.lock](../environment/requirements.lock), not just these major versions.

Rebuild in an isolated fresh root following [historical input materialization](../reproducibility/materialize-inputs-v001/REBUILD-FROM-GIT.md). Select the exact manifest/TAR epoch and its separately bound supplements; verify nested source-manifest closure, including historical README repairs. Restore the hashed wheel archive using the [offline environment procedure](../environment/wheel-archive-candidate/OFFLINE-ENVIRONMENT-CHECK.md), then require 199 exact package/version/metadata matches and `uv pip check`. An online hash-locked fallback is [rebuild_environment.py](../scripts/rebuild_environment.py); do not resolve or upgrade dependencies.

Restore and verify every model/tokenizer file with [restore_models.py](../scripts/restore_models.py) and [models.lock.json](../environment/models.lock.json), at the recorded `/workspace/models/...` paths. Model bytes, wheel archives, image layers and a compatible host NVIDIA driver remain required external artifacts. SM120 hardware, CUDA 13.2 `nvcc`/`ptxas`, Ninja and the recorded system compiler are needed for cold JIT builds. Host drivers were 595.91.07 on A and 595.112.07 on B; their inventories remain separate. A container does not reproduce the host GPU/driver. [Cold rebuild 014](../research/COLD-REBUILD-014.md) proves the recorded library-offline rebuild, not an indefinitely self-contained OS restore. B's final cache inventory and small autotune archive are in this directory; its large cache backup is local outside Git and is driver/path dependent.

For serving, materialize the reviewed 026 launcher/config pair, including its persistent-runtime handling, with the launcher at `/workspace/ripple-opt/serve_guarded.py`, stage the selected config with a **fresh run ID**, and launch it with the pinned `/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python`. Re-run startup, ordinary tools/schema/streaming, independent two-near-limit-request capacity, long decoding and the final held-out gates before promotion. Preserve final startup logs and peak memory; a rebuild or successful load alone is not a performance or quality pass.

Access through a private SSH tunnel using current Pod A connection details from Runpod, not B's retired address:

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_ed25519_runpod_codex" -p SSH_PORT -N -L 18000:127.0.0.1:8000 root@SSH_HOST
```

Set the client base URL to `http://127.0.0.1:18000/v1`, model `ripple`, and supply its API key through a private client environment variable. The server key is `/workspace/ripple-opt/secrets/api.key` (mode 0600); its value is intentionally absent from Git and this handoff. The guard supplies `VLLM_API_KEY` to the server. Keep loopback binding: the benchmark dev-mode administrative/cache routes are not all protected by OpenAI API-key middleware.

Ordinary tool calling, streaming, schema output and tool round trips passed the recorded probes. Reference 026 additionally loads the Python `ripple-prefill-v003` reasoning parser (SHA256 `de648a550ca17f099b2cd23845c5b37a70ddade11b0babfaa9eabbfc8d165ec7`) with XGrammar. Its optional explicit assistant-`<think>` prefill mode supports JSON schema; **prefilled tools are unsupported**, as are regex/choice/arbitrary-grammar/bare-`json_object` substitutions in that opted-in mode. Normal non-prefilled tools use the native path. These limits do not imply ordinary tools are unavailable. This profile uses no vLLM core or custom CUDA/kernel patch; B006 used the native reasoning parser, so its raw results do not replace the combined parser's final gates.
