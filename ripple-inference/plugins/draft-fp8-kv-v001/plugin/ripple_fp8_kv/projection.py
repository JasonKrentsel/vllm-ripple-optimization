"""Derived K/V rows using the already-quantized FP8 bytes and scales."""

from dataclasses import replace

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


class DerivedKVProjection(nn.Module):
    """One CUTLASS FP8 GEMM, ordered [K0,V0,K1,V1,...]."""

    def __init__(self, weights, scales, first_kernel):
        super().__init__()
        self.register_buffer("weight", torch.cat(weights, dim=0).t())
        self.register_buffer("weight_scale", torch.cat(scales, dim=0))
        self.input_scale = None
        self.input_scale_ub = None
        config = replace(first_kernel.config, weight_shape=(10240, 5120))
        self.kernel = CutlassFP8ScaledMMLinearKernel(
            config, tuple(first_kernel.layer_param_names)
        )
        self.kernel.process_weights_after_loading(self)
        require(self.kernel.logical_output_size == 10240, "wrong derived width")
        require(self.weight.stride() == (1, 5120), "derived layout changed")
        for i, (weight, scale) in enumerate(zip(weights, scales, strict=True)):
            sl = slice(i * 2048, (i + 1) * 2048)
            actual = self.weight.t()[sl].contiguous().view(torch.uint8)
            expected = weight.contiguous().view(torch.uint8)
            require(torch.equal(actual, expected), "FP8 bytes changed on copy")
            require(torch.equal(self.weight_scale[sl], scale), "scales changed")

    def forward(self, normalized_context_states):
        return self.kernel.apply_weights(self, normalized_context_states, None)


def build_projection(model):
    """Build the derived module only for the audited, post-loaded layout."""
    from vllm.model_executor.models.ricursive_dflash2 import RicursiveDFlash2Model

    require(type(model) is RicursiveDFlash2Model, "wrong draft model class")
    require(not envs.VLLM_BATCH_INVARIANT, "batch-invariant mode unaudited")
    require(get_tensor_model_parallel_world_size() == 1, "TP must be 1")
    require(model._fused_kv_weight is None, "raw fused path already exists")
    require(model._context_kv_proj is None, "dedicated projection already exists")
    require(len(model.layers) == 5, "expected five layers")
    require(list(model.config.no_rope_layers) == [4], "NoPE layout changed")
    weights, scales, kernels = [], [], []
    for layer in model.layers:
        attn, proj = layer.self_attn, layer.self_attn.qkv_proj
        method = proj.quant_method
        require(type(method) is Fp8PtpcOnlineLinearMethod, "not exact online PTPC")
        kernel = method.fp8_linear
        require(type(kernel) is CutlassFP8ScaledMMLinearKernel, "not CUTLASS FP8")
        require(method.activation_quant_key == kFp8DynamicTokenSym, "not token FP8")
        require(method.weight_quant_key == kFp8StaticChannelSym, "not channel FP8")
        processed = getattr(
            proj, "_already_called_process_weights_after_loading", False
        )
        require(processed, "weights not postprocessed")
        require(proj.bias is None, "bias unaudited")
        require(getattr(proj, "input_scale", None) is None, "static activation scale")
        require(getattr(proj, "input_scale_ub", None) is None, "activation bound")
        dims = (attn.q_size, attn.kv_size, attn.num_kv_heads, attn.head_dim)
        require(dims == (10240, 1024, 8, 128), "attention dimensions changed")
        require(tuple(proj.weight.shape) == (5120, 12288), "weight shape changed")
        require(proj.weight.stride() == (1, 5120), "weight layout changed")
        require(proj.weight.dtype == torch.float8_e4m3fn, "FP8 dtype changed")
        require(proj.weight.device.type == "cuda", "requires loaded CUDA weights")
        require(torch.cuda.get_device_capability(proj.weight.device) == (12, 0),
                "only SM120 audited")
        require(tuple(proj.weight_scale.shape) == (12288, 1), "scale shape changed")
        require(proj.weight_scale.dtype == torch.float32, "scale dtype changed")
        require(proj.weight_scale.is_contiguous(), "scale layout changed")
        require(proj.weight_scale.device == proj.weight.device, "scale device")
        require(bool(torch.isfinite(proj.weight_scale).all()), "nonfinite scales")
        require(bool((proj.weight_scale > 0).all()), "nonpositive scales")
        require(not getattr(proj.weight, "_vllm_is_uva_offloaded", False), "offload")
        require(not hasattr(proj, "lora_a_stacked"), "LoRA wrapper unaudited")
        weights.append(proj.weight.detach().t()[attn.q_size:])
        scales.append(proj.weight_scale.detach()[attn.q_size:])
        kernels.append(kernel)
    first = kernels[0]
    names = ("weight", "weight_scale", "input_scale", "input_scale_ub")
    require(tuple(first.layer_param_names) == names, "unexpected parameter aliases")
    require(first.config.input_dtype == torch.bfloat16, "activation source not BF16")
    require(first.config.out_dtype in (None, torch.bfloat16), "result not BF16")
    require(tuple(first.config.weight_shape) == (12288, 5120), "kernel shape")
    for kernel in kernels[1:]:
        require(kernel.config == first.config, "layer kernel configs differ")
        require(tuple(kernel.layer_param_names) == names, "parameter aliases differ")
    return DerivedKVProjection(weights, scales, first)
