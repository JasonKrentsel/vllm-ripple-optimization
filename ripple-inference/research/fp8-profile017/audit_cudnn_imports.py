"""Primary-only CPU preflight: run with CUDA_VISIBLE_DEVICES='' outside timing."""

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path


def main():
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "":
        raise RuntimeError("Run this import-only probe with CUDA_VISIBLE_DEVICES=''")
    import torch

    if torch.cuda.is_initialized():
        raise RuntimeError("CUDA initialized before probe")
    import cudnn
    import flashinfer.gemm.gemm_base as gemm

    versions = {name: importlib.metadata.version(name) for name in (
        "flashinfer-python", "nvidia-cudnn-frontend", "nvidia-cudnn-cu13")}
    expected = {"flashinfer-python": "0.7.4", "nvidia-cudnn-frontend": "1.32.3",
                "nvidia-cudnn-cu13": "9.24.0.43"}
    if versions != expected:
        raise RuntimeError("Installed cuDNN/FlashInfer versions differ from audited lock")
    gemm._check_cudnn_fp4_availability()
    if not gemm.CUDNN_AVAILABLE or not hasattr(cudnn.data_type, "FP4_E2M1"):
        raise RuntimeError("Required cuDNN FP4 API unavailable")
    source = Path(gemm.__file__)
    initialized = torch.cuda.is_initialized()
    result = {
        "versions": versions, "cudnn_backend_version": cudnn.backend_version(),
        "cudnn_available": bool(gemm.CUDNN_AVAILABLE),
        "fp4_api_available": hasattr(cudnn.data_type, "FP4_E2M1"),
        "workspace_default_bytes": gemm.DEFAULT_WORKSPACE_SIZE,
        "flashinfer_gemm_source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "cuda_initialized": initialized,
        "status": "IMPORT_VERSION_ONLY_NO_SHAPE_OR_DEVICE_EXECUTION",
    }
    if initialized:
        raise RuntimeError("Unexpected CUDA initialization during import-only probe")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
