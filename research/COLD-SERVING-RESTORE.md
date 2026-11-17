# Cold serving restore for the pinned vLLM environment

Status: the primary agent reports a fresh offline package restore passed in `/workspace/ripple-opt/venvs/vllm-offline-check-001`: 199 exact versions and WHEEL/METADATA text hashes, a new cache, and `uv pip check` exit zero. **Cold GPU serving remains untested.** This audit performed no remote action and did not alter launch parameters or old caches.

The audited versions are vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`, Torch `2.14.0+cu132` / `08187d9e0fba026dc8217405802ab5381dc88d90`, FlashInfer 0.7.4, Triton 3.8.0, CUTLASS DSL 4.8.0, Transformers 5.23.0 and huggingface_hub 2.4.0. [The source manifest](cold-serving-sources.json) records immutable commits, paths and local source hashes. Release-source inspection does not by itself prove wheel source bytes are identical; compare the critical installed files with these hashes before the rehearsal. No package imports are needed for that comparison.

## Cache and offline controls

| Layer | Exact control and behavior | Source |
|---|---|---|
| vLLM compile/startup caches | `VLLM_CACHE_ROOT` relocates default compiler/startup storage. If the configuration explicitly supplies `compilation_config.cache_dir`, that path wins: inspect it and require it to be empty/isolated too. Set `VLLM_ASSETS_CACHE` separately; its default uses the generic cache root, not necessarily the explicit vLLM root. | [envs.py](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/envs.py#L767), [backends.py](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/compilation/backends.py#L1082) |
| Inductor and Triton | `TORCHINDUCTOR_CACHE_DIR` is useful initially, but **vLLM overwrites it** to `<model-local-compile-cache>/inductor_cache`. An explicitly supplied `TRITON_CACHE_DIR` is retained. Thus setting only the Torch variable does not isolate the whole serving process. | [initialize_inductor_cache](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/compilation/compiler_interface.py#L28), [Torch paths](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/torch/_inductor/runtime/cache_dir_utils.py#L15) |
| Triton auxiliary paths | `TRITON_HOME`, `TRITON_DUMP_DIR`, `TRITON_OVERRIDE_DIR` supplement `TRITON_CACHE_DIR`. Reject an inherited custom `TRITON_CACHE_MANAGER` or `TRITON_REMOTE_CACHE_BACKEND` unless explicitly audited; the normal manager is local file storage. Do not enable kernel overrides. | [knobs.py](https://github.com/triton-lang/triton/blob/c01b6774b1865984607d89d89d3a10833de92037/python/triton/knobs.py#L344), [cache manager](https://github.com/triton-lang/triton/blob/c01b6774b1865984607d89d89d3a10833de92037/python/triton/runtime/cache.py#L238) |
| Torch extension builds | `TORCH_EXTENSIONS_DIR` controls default C++/CUDA extension build storage. Explicit extension build directories can override it. | [cpp_extension.py](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/torch/utils/cpp_extension.py#L2802) |
| FlashInfer JIT | `FLASHINFER_WORKSPACE_BASE` yields `<base>/.cache/flashinfer/<version>/<arch>/cached_ops` and `generated`. It is a **base**, not the final directory. Packaged AOT modules remain legitimate wheel artifacts, not an old writable cache. | [jit/env.py](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/jit/env.py#L60) |
| FlashInfer external artifacts | Explicit `FLASHINFER_CUBIN_DIR` overrides an installed cubin package/default cache. `FLASHINFER_NO_DOWNLOAD=1` makes `get_artifact` reject a missing or checksum-invalid artifact before fetching. It checks truthiness, so **do not set it to `0`** expecting it disabled. | [directory selection](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/jit/env.py#L85), [get_artifact](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/jit/cubin_loader.py#L248) |
| Autotune records | Isolate `FLASHINFER_AUTOTUNE_CACHE_DIR` and `VLLM_FLASHINFER_AUTOTUNE_CACHE_DIR`. This removes previous tuning results; retuning may choose a different tactic even with identical engine parameters. Record the resulting files and dispatches. Do not change the autotune enable/skip/timer flags. | [FlashInfer cache root](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/autotune_cache.py#L238), [vLLM variable](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/envs.py#L1944) |
| CuTe DSL | `CUTE_DSL_CACHE_DIR` relocates its JIT cache. Preserve compiler/debug/cache-enable flags and runtime library selection. | [environment manager](https://github.com/NVIDIA/cutlass/blob/098de2a652cf8f00fd70b2df54051c7eccbb855a/python/CuTeDSL/cutlass/base_dsl/env_manager.py#L800) |
| CUDA driver JIT | `CUDA_CACHE_PATH` isolates the driver cache. Do not force PTX JIT or disable caching: those would change the tested execution path. | [NVIDIA CUDA environment variables](https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/environment-variables.html) |
| Model/tokenizer/custom code | `HF_HOME`, `HF_HUB_CACHE`, `HF_ASSETS_CACHE`, `HF_XET_CACHE`, `HF_MODULES_CACHE` isolate Hugging Face data/code caches. Use the unchanged complete local model/draft snapshot paths. `HF_HUB_OFFLINE=1` (and compatibility alias `TRANSFORMERS_OFFLINE=1`) blocks Hub HTTP and forces local resolution. | [Hub constants](https://github.com/huggingface/huggingface_hub/blob/3739729b86489e4ae28b5a62e622be320b141493/src/huggingface_hub/constants.py#L160), [Hub HTTP](https://github.com/huggingface/huggingface_hub/blob/3739729b86489e4ae28b5a62e622be320b141493/src/huggingface_hub/utils/_http.py#L292), [Transformers modules](https://github.com/huggingface/transformers/blob/52b080b6416a7897e2af90febeb4dfad22b84d19/src/transformers/utils/hub.py#L108) |

## Proposed environment overlay

Choose a new numbered root, refuse an existing directory/symlink, and record its absence before creating it. Leave old caches intact. Apply this overlay to the owned guard/engine launch; do not change the model, draft, precision, memory, graph, speculative-token, scheduler or kernel-backend settings. Change only the executable/virtualenv path to the restored environment and record that change. Preserve the existing guard and its full-device 70-billion-byte ceiling.

```bash
COLD=/workspace/ripple-opt/cold-serving-check-001
# Refuse any existing path, validate its resolved parent, then create this new root.
export XDG_CACHE_HOME="$COLD/xdg"
export VLLM_CACHE_ROOT="$COLD/vllm"
export VLLM_ASSETS_CACHE="$COLD/vllm-assets"
export TORCHINDUCTOR_CACHE_DIR="$COLD/inductor-initial"
export TRITON_CACHE_DIR="$COLD/triton/cache"
export TRITON_HOME="$COLD/triton-home"
export TRITON_DUMP_DIR="$COLD/triton/dump"
export TRITON_OVERRIDE_DIR="$COLD/triton/override"
export TORCH_EXTENSIONS_DIR="$COLD/torch-extensions"
export FLASHINFER_WORKSPACE_BASE="$COLD/flashinfer-base"
export FLASHINFER_CUBIN_DIR="$COLD/flashinfer-cubins"
export FLASHINFER_AUTOTUNE_CACHE_DIR="$COLD/flashinfer-autotune"
export VLLM_FLASHINFER_AUTOTUNE_CACHE_DIR="$COLD/vllm-flashinfer-autotune"
export CUTE_DSL_CACHE_DIR="$COLD/cute-dsl"
export CUDA_CACHE_PATH="$COLD/cuda-driver"
export HF_HOME="$COLD/huggingface"
export HF_HUB_CACHE="$COLD/huggingface/hub"
export HF_ASSETS_CACHE="$COLD/huggingface/assets"
export HF_XET_CACHE="$COLD/huggingface/xet"
export HF_MODULES_CACHE="$COLD/huggingface/modules"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 FLASHINFER_NO_DOWNLOAD=1
export HF_HUB_DISABLE_TELEMETRY=1 VLLM_NO_USAGE_STATS=1
export TORCHINDUCTOR_FX_GRAPH_REMOTE_CACHE=0
export TORCHINDUCTOR_AUTOTUNE_REMOTE_CACHE=0
export TORCHINDUCTOR_BUNDLED_AUTOTUNE_REMOTE_CACHE=0
```

The Torch remote-cache variables are supported by the [pinned config](https://github.com/pytorch/pytorch/blob/08187d9e0fba026dc8217405802ab5381dc88d90/torch/_inductor/config.py#L25); vLLM telemetry opt-out is in [usage_lib.py](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/usage/usage_lib.py#L55). Require custom remote-cache/override settings to be absent rather than silently changing an unexpected inherited setup. Keep `HOME`, architecture variables, compiler variables, PATH and CUDA paths intact except for the intended restored-venv executable prefix; record them. Do not set `FLASHINFER_DISABLE_JIT`, bypass version/checksum checks, or run download/cache-clearing commands.

## Two distinct outcomes

1. **Strict empty writable caches:** start with an empty FlashInfer cubin directory as well. The 199-package inventory includes `flashinfer-python` but no `flashinfer-cubin` or `flashinfer-jit-cache` distribution. A missing-artifact failure is therefore plausible and informative. Stop on the first missing artifact, retain its exact relative path/checksum and logs, and report that wheels plus models were insufficient. Do not silently unset offline controls or switch a backend.
2. **Cold generated caches with archived binary dependencies:** if external cubins/headers are required, archive the exact checksum-verified dependency tree from the existing successful installation into a separate immutable artifact set. Hash every file, preserve relative paths and source/version provenance, then use a new empty runtime tree populated only from that archive. Label the cubin inputs as archived dependencies, not an empty cubin cache. Keep generated `.so`/Triton/Inductor/driver caches empty. This can establish offline reconstruction with declared binary dependencies; it is a different claim from compiling every kernel from source.

`FLASHINFER_NO_DOWNLOAD` protects `get_artifact`; lower-level `download_file` and explicit `download_artifacts` utilities still contain HTTP paths. Do not invoke download CLIs in the rehearsal. Hugging Face offline and uv offline settings are library-specific. The primary's network-namespace preflight failed with `Operation not permitted`; **there is no OS-enforced network isolation proof**. Unexpected custom model code, plugins or unexamined optional backends could still perform network I/O. This audit covers the selected vLLM/FlashInfer/Torch/Triton path, not every optional installed backend.

## Toolchain and evidence

Fresh JIT builds need the actual system compiler/toolchain, not only pip wheels. Recorded `/usr/local/cuda/bin/nvcc` and `ptxas` are CUDA 13.2.86, GCC/G++ 13.3.0, glibc 2.39, driver 595.91.07 and SM120. FlashInfer resolves CUDA from `CUDA_HOME`/`CUDA_PATH`, PATH nvcc or `/usr/local/cuda`, and builds with `CXX`/`CC` and optional `FLASHINFER_NVCC`; see [cpp_ext.py](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/jit/cpp_ext.py#L47). Triton normally uses its packaged NVIDIA tools, with `TRITON_PTXAS_PATH`/related overrides supported in [knobs.py](https://github.com/triton-lang/triton/blob/c01b6774b1865984607d89d89d3a10833de92037/python/triton/knobs.py#L194). Record the tool paths/hashes actually used; the installed NVIDIA wheel versions do not prove the system nvcc version.

Save the source hash check, original config/hash, environment delta, restored package report, initial empty-directory manifest, full startup/JIT logs, toolchain hashes, every newly created cache/artifact hash, guard telemetry, feature responses and capacity results. Successful startup alone is insufficient: verify tools, structured output, natural reasoning and the two independent near-128K contexts under the guard. Rank speed only in a separate warmed matched benchmark. No result on this 96 GB SM120 device proves behavior on the untested 72 GB destination.
