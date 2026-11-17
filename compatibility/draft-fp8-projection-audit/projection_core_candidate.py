"""UNEXECUTED research candidate for vLLM 2deea9af9, draft012 only.

No automatic registration, monkeypatch, model loading, or GPU work on import.
The caller must invoke build_projection AFTER ordinary weight postprocessing,
validate it against the original path, and install it BEFORE compile/capture.
Not a checkpoint loader; do not use with weight reload, LoRA, TP, or offload.
"""
from dataclasses import replace


def build_projection(model):
    """Return a derived FP8 KV-only module; leave the model unchanged."""
    import torch
    from torch import nn
    from vllm import envs
    from vllm.distributed import get_tensor_model_parallel_world_size
    from vllm.model_executor.kernels.linear.scaled_mm import (
        CutlassFP8ScaledMMLinearKernel,
    )
    from vllm.model_executor.layers.quantization.online.fp8 import (
        Fp8PtpcOnlineLinearMethod,
    )
    from vllm.model_executor.layers.quantization.utils.quant_utils import (
        kFp8DynamicTokenSym,
        kFp8StaticChannelSym,
    )

    def require(condition, reason):
        if not condition:
            raise RuntimeError("FP8 KV-only candidate refused: " + reason)

    require(type(model).__name__ == "RicursiveDFlash2Model", "wrong model")
    require(not envs.VLLM_BATCH_INVARIANT, "batch-invariant mode unaudited")
    require(get_tensor_model_parallel_world_size() == 1, "TP must be 1")
    require(model._fused_kv_weight is None, "raw fused path already exists")
    require(model._context_kv_proj is None, "dedicated projection already exists")
    require(len(model.layers) == 5, "expected five layers")
    weights, scales, methods = [], [], []
    for layer in model.layers:
        attn, proj = layer.self_attn, layer.self_attn.qkv_proj
        method = proj.quant_method
        require(type(method) is Fp8PtpcOnlineLinearMethod, "not exact online PTPC")
        require(type(method.fp8_linear) is CutlassFP8ScaledMMLinearKernel,
                "not exact CUTLASS FP8 kernel")
        require(method.activation_quant_key == kFp8DynamicTokenSym,
                "activation quantization changed")
        require(method.weight_quant_key == kFp8StaticChannelSym,
                "weight quantization changed")
        require(getattr(proj, "_already_called_process_weights_after_loading", False),
                "weights not postprocessed")
        require(proj.bias is None, "bias unaudited")
        require(getattr(proj, "input_scale", None) is None, "static activation scale")
        require(getattr(proj, "input_scale_ub", None) is None, "activation scale bound")
        require((attn.q_size, attn.kv_size, attn.num_kv_heads, attn.head_dim)
                == (10240, 1024, 8, 128), "attention dimensions changed")
        require(tuple(proj.weight.shape) == (5120, 12288), "weight shape changed")
        require(tuple(proj.weight.stride()) == (1, 5120), "weight layout changed")
        require(proj.weight.dtype == torch.float8_e4m3fn, "FP8 dtype changed")
        require(proj.weight.device.type == "cuda", "requires loaded CUDA weights")
        require(tuple(proj.weight_scale.shape) == (12288, 1), "scale shape changed")
        require(proj.weight_scale.dtype == torch.float32, "scale dtype changed")
        weights.append(proj.weight.detach().t()[attn.q_size:])
        scales.append(proj.weight_scale.detach()[attn.q_size:])
        methods.append(method)

    first_kernel = methods[0].fp8_linear
    for method in methods[1:]:
        require(method.fp8_linear.config == first_kernel.config,
                "layer kernel configs differ")
        require(tuple(method.fp8_linear.layer_param_names)
                == tuple(first_kernel.layer_param_names), "parameter aliases differ")
    require(tuple(first_kernel.layer_param_names)
            == ("weight", "weight_scale", "input_scale", "input_scale_ub"),
            "unexpected parameter names")
    require(first_kernel.config.input_dtype == torch.bfloat16,
            "expected BF16 activation source")
    require(first_kernel.config.out_dtype in (None, torch.bfloat16),
            "expected BF16 result")

    class DerivedKVProjection(nn.Module):
        def __init__(self):
            super().__init__()
            # Copy existing FP8 bytes. Preserve column-major [K,N], with all
            # layers ordered [K0,V0,K1,V1,...]. No de/requantization occurs.
            self.register_buffer("weight", torch.cat(weights, dim=0).t())
            self.register_buffer("weight_scale", torch.cat(scales, dim=0))
            self.input_scale = None
            self.input_scale_ub = None
            config = replace(first_kernel.config, weight_shape=(10240, 5120))
            self.kernel = CutlassFP8ScaledMMLinearKernel(
                config, tuple(first_kernel.layer_param_names))
            # All dimensions are already aligned. This sets/validates the
            # logical width without invoking the online quantization loader.
            self.kernel.process_weights_after_loading(self)

        def forward(self, normalized_context_states):
            return self.kernel.apply_weights(self, normalized_context_states, None)

    return DerivedKVProjection()


def install_after_validation(model, projection):
    """Call only after numerical validation, before compile/capture. No reloads."""
    if model._context_kv_proj is not None or model._fused_kv_weight is not None:
        raise RuntimeError("Context projection already configured")
    model._context_kv_proj = projection

