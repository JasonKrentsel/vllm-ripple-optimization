# SGLang0.5.19 pinned install resolution

The failure under `--only-binary :all:` does not require changing versions or compiling CUDA Tile. PyPI's cuda-tile1.6.0rc5 release contains only a6.9KB downloader stub. Its pyproject declares the `wheel_stub.buildapi` backend and NVIDIA's package index. The actual CPython3.12 Linux x86_64 wheel exists on that index. [PyPI release](https://pypi.org/project/cuda-tile/1.6.0rc5/), [NVIDIA package index](https://pypi.nvidia.com/cuda-tile/)

Preferred narrow fix: add `--constraint <path>/sglang-nvidia-wheel-constraint.txt` to the existing uv compile invocation. Keep the existing SGLang/Torch/FlashInfer pins and `--only-binary :all:`. The constraint identifies the exact wheel, avoiding broad changes to index precedence. The resulting generated lock should retain the direct URL and hash. Copy the small wheel into the artifact wheelhouse if durable rebuilds require independence from its live URL.

Verified artifact:

```text
https://pypi.nvidia.com/cuda-tile/cuda_tile-1.6.0rc5-cp312-cp312-manylinux2014_x86_64.whl
sha256:b74c20348210d2182cd998a0ecb60c518989a79b28592d72eb8294b38ddb93d7
```

The downloaded bytes match NVIDIA's index hash. METADATA identifies cuda-tile1.6.0rc5, Python>=3.10,<3.15, and a required dependency on typing-extensions. Its cuda-toolkit[nvcc,nvvm,tileiras]>=13.2,<13.5 dependency applies only to optional extra`tileiras`. FlashInfer0.6.18 requests plain cuda-tile>=1.4.0, so this dependency does not by itself require a CUDA compiler/toolkit installation. Runtime JIT requirements of whatever kernels are actually selected remain separate.

An alternative is adding NVIDIA's index to resolution, but account for uv's index-priority behavior and scope packages appropriately. Another alternative is allowing the sdist and using the stub installer, which downloads the same wheel. That adds a build-time network step and is less explicit for a hash-locked reproducible environment. [Upstream SGLang installer issue](https://github.com/sgl-project/sglang/issues/35912) also documents wheel-stub resolver sensitivity in older uv releases; check uv>=0.12 if using the stub path.

No remote install or root-repository change was performed by the compatibility agent. The direct wheel, metadata, stub source archive, and NVIDIA index snapshot are saved under evidence/.

## Compressed-tensors0.18.0 schema result

Source audit finds no incompatibility between the target's quantization config and the parser used by SGLang0.5.19. This is not an executed installed-library parse.

- All keys in the target's four weight/input QuantizationArgs dictionaries exist in0.18.0. Its validator forbids unknown fields, so this check matters.
- FP8 attention uses float8 channel weights and dynamic token input quantization, both accepted.
- NVFP4 MLP uses float4 tensor_group, group_size16, local dynamic input scales, and torch.float8_e4m3fn scale dtype, all accepted.
- `actorder=static` aliases weight ordering during calibration. It does not imply a runtime g_idx permutation. The target index has no such extra parameter.
- Observer names are strings in this schema. `nvfp4_expanded_imatrix` is not looked up as a runtime observer by SGLang's loader; it describes the export/calibration recipe.
- SGLang's CT parser reads QuantizationArgs for each group, preserves each group's concrete format, and does not compare the exporter version string against its installed library version. The empty transform/sparsity dictionaries and null KV scheme do not introduce additional encoded weight transforms.

Primary sources: [QuantizationArgs at CT0.18.0 commit](https://github.com/vllm-project/compressed-tensors/blob/ac8e2ba82f4e0d5eaa40069f8fc642738f124cd4/src/compressed_tensors/quantization/quant_args.py), [TorchDtype validation](https://github.com/vllm-project/compressed-tensors/blob/ac8e2ba82f4e0d5eaa40069f8fc642738f124cd4/src/compressed_tensors/utils/type.py), [SGLang0.5.19 CT parser](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/compressed_tensors/compressed_tensors.py).

The public compressed-tensors0.18.0 wheel was inspected without import; its SHA256 is91168237c2d815614c44dfc354c61c613085c811dabbb2ccdb929e9aaa313b8f. The Git tag is`0.18.0` without a leading v.

Run `python check_ct_schema.py /target/config.json --sglang-parser` inside the isolated installed environment to close the remaining parse check. The helper checks the installed CT version, parses all four dictionaries, optionally invokes SGLang's actual CT parser, and prints normalized values. It does not load a model or deliberately allocate GPU tensors. The helper was compiled locally; dependency imports were not executed by this agent.
