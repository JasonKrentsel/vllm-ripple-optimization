"""Import-only B12x preflight: hide GPUs; do not construct models/run kernels.

Run in the pinned vLLM venv outside measured benchmark intervals. A pass proves
dependency exports/config syntax, not SM120 execution, numerics, or performance.
"""
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import argparse
import hashlib
import importlib
import importlib.metadata as metadata
import json
from pathlib import Path
import shutil
import sys


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
expected = {
    "vllm": "0.34.0rc1.dev643+g2deea9af9",
    "torch": "2.14.0+cu132",
    "flashinfer-python": "0.7.4",
    "nvidia-cutlass-dsl": "4.8.0",
    "nvidia-cutlass-dsl-libs-base": "4.8.0",
    "nvidia-cutlass-dsl-libs-core": "4.8.0",
    "nvidia-cutlass-dsl-libs-cu13": "4.8.0",
    "compressed-tensors": "0.20.1",
    "apache-tvm-ffi": "0.1.11",
    "ninja": "1.13.2",
}
report = {"scope": "CPU import/config eligibility only; no CUDA kernel, model load, compilation or benchmark requested",
          "python": sys.version, "cuda_visible_devices_forced_empty": True,
          "versions": {}, "checks": {}, "errors": [], "source_hashes": {}}
torch = None
for name, version in expected.items():
    try:
        actual = metadata.version(name)
        report["versions"][name] = {"expected": version, "actual": actual, "match": actual == version}
    except metadata.PackageNotFoundError:
        report["versions"][name] = {"expected": version, "actual": None, "match": False}
report["checks"]["package_versions_match_pinned_environment"] = all(v["match"] for v in report["versions"].values())
report["tools"] = {name: shutil.which(name) for name in ("ninja", "nvcc", "ptxas")}
report["checks"]["ninja_and_nvcc_discoverable"] = bool(report["tools"]["ninja"] and report["tools"]["nvcc"])
report["checks"]["batch_invariant_not_forcing_other_kernel"] = os.environ.get("VLLM_BATCH_INVARIANT", "0") not in ("1", "true", "True")
report["checks"]["b12x_kernel_not_explicitly_disabled"] = "FlashInferB12xNvFp4LinearKernel" not in os.environ.get("VLLM_DISABLED_KERNELS", "")

try:
    torch = importlib.import_module("torch")
    report["checks"]["cuda_uninitialized_before_imports"] = not torch.cuda.is_initialized()
    def forbidden_cuda_init(*unused_args, **unused_kwargs):
        raise RuntimeError("CUDA initialization is forbidden in this import-only audit")
    torch.cuda.init = forbidden_cuda_init
    torch.cuda._lazy_init = forbidden_cuda_init
    importlib.import_module("cutlass")
    importlib.import_module("cutlass.cute")
    gemm = importlib.import_module("flashinfer.gemm")
    exports = {name: hasattr(gemm, name) for name in (
        "Sm120B12xBlockScaledDenseGemmKernel", "Sm120BlockScaledDenseGemmKernel", "mm_fp4")}
    report["flashinfer_gemm_exports"] = exports
    report["checks"]["b12x_class_export_present"] = exports["Sm120B12xBlockScaledDenseGemmKernel"] or exports["Sm120BlockScaledDenseGemmKernel"]
    report["checks"]["mm_fp4_export_present"] = exports["mm_fp4"]
    vf = importlib.import_module("vllm.utils.flashinfer")
    report["checks"]["vllm_b12x_dependency_probe"] = bool(vf.has_flashinfer_b12x_gemm())
    kernel = importlib.import_module("vllm.config.kernel")
    config = kernel.KernelConfig(linear_backend_per_quant={"nvfp4_w4a4": "flashinfer_b12x"})
    report["checks"]["per_quant_override_parses"] = config.linear_backend_per_quant == {"nvfp4_w4a4": "flashinfer_b12x"}
    report["checks"]["global_linear_backend_remains_auto"] = config.linear_backend == "auto"
    dist = metadata.distribution("vllm")
    for relative in (
        "vllm/config/kernel.py", "vllm/model_executor/kernels/linear/__init__.py",
        "vllm/model_executor/kernels/linear/nvfp4/flashinfer.py", "vllm/utils/flashinfer.py"):
        data = Path(dist.locate_file(relative)).read_bytes()
        report["source_hashes"][relative] = hashlib.sha256(data).hexdigest()
    selector = Path(dist.locate_file("vllm/model_executor/kernels/linear/__init__.py")).read_text()
    report["checks"]["installed_selector_uses_exact_quantization_key"] = '"nvfp4_w4a16" if use_a16 else "nvfp4_w4a4"' in selector
except Exception as exc:
    report["errors"].append({"type": type(exc).__name__, "message": str(exc)[:1500]})
finally:
    if torch is not None:
        report["checks"]["cuda_uninitialized_after_imports"] = not torch.cuda.is_initialized()
report["passed"] = bool(report["checks"]) and all(report["checks"].values()) and not report["errors"]
report["limitations"] = ["Device-specific is_supported() is intentionally not called with GPUs hidden.",
                         "Import availability does not prove compilation, kernel dispatch, numerics or speed.",
                         "No package installation or environment mutation outside this child process was performed."]
args.output.parent.mkdir(parents=True, exist_ok=True)
with args.output.open("x", encoding="utf-8", newline="\n") as f:
    json.dump(report, f, indent=2)
    f.write("\n")
print(json.dumps({"output": str(args.output), "passed": report["passed"], "errors": report["errors"]}))
raise SystemExit(0 if report["passed"] else 1)
