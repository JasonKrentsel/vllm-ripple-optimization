"""Mandatory real-GPU startup gate, not an end-to-end quality or speed test."""

import torch

from .projection import require


def _compare(actual, expected):
    require(actual.shape == expected.shape, "projection result shape")
    require(actual.dtype == expected.dtype == torch.bfloat16, "projection dtype")
    require(bool(torch.isfinite(actual).all()), "nonfinite candidate output")
    require(bool(torch.isfinite(expected).all()), "nonfinite reference output")
    delta = actual.float() - expected.float()
    rmse = delta.square().mean().sqrt()
    denom = expected.float().square().mean().sqrt().clamp_min(1e-8)
    stats = {
        "max_abs": float(delta.abs().max()),
        "nrmse": float(rmse / denom),
        "exact_fraction": float((actual == expected).float().mean()),
    }
    torch.testing.assert_close(actual, expected, rtol=1 / 64, atol=1 / 64)
    require(stats["nrmse"] <= 1 / 256, "projection NRMSE exceeds gate")
    return stats


@torch.inference_mode()
def validate_projection(model, projection, max_rows):
    """Check eager projection and replay two dynamic inputs through each graph."""
    require(not torch.cuda.is_current_stream_capturing(), "already capturing")
    require(model._context_kv_proj is None, "gate requires original fallback")
    device = projection.weight.device
    generator = torch.Generator(device=device).manual_seed(20261116)

    def inputs(rows, pattern):
        x = torch.randn(rows, 5120, dtype=torch.bfloat16,
                        device=device, generator=generator)
        if pattern == "zero":
            x.zero_()
        elif pattern == "outliers":
            x[:, ::127] *= 64
            x[:, 1::127] *= 0.001
        return x

    def reference(x):
        require(model._context_kv_proj is None, "reference path was replaced")
        return model._project_context_kv_token_major(x, x.shape[0], 5, 8, 128)

    def candidate(x):
        normalized = model._normalize_context_states(x)
        return projection(normalized).view(x.shape[0], 5, 2, 8, 128)

    result = {
        "policy": {"rtol": 1 / 64, "atol": 1 / 64, "max_nrmse": 1 / 256},
        "eager": [], "cuda_graph": [], "integration": [],
    }
    rows_set = sorted({1, 2, 7, 8, 16, 31, 127, max_rows})
    for rows in rows_set:
        patterns = ("normal", "zero", "outliers") if rows in (8, 16, max_rows) \
            else ("normal",)
        for pattern in patterns:
            x = inputs(rows, pattern)
            expected, actual = reference(x), candidate(x)
            stats = _compare(actual, expected)
            result["eager"].append({"rows": rows, "pattern": pattern, **stats})
            del expected, actual, x

    for rows in (8, 16):
        x = inputs(rows, "normal")
        stream = torch.cuda.Stream(device=device)
        stream.wait_stream(torch.cuda.current_stream(device))
        with torch.cuda.stream(stream):
            for _ in range(3):
                candidate(x)
        torch.cuda.current_stream(device).wait_stream(stream)
        torch.cuda.synchronize(device)
        graph = torch.cuda.CUDAGraph()
        try:
            with torch.cuda.graph(graph, stream=stream):
                captured = candidate(x)
            for pattern in ("normal", "outliers"):
                x.copy_(inputs(rows, pattern))
                expected = reference(x)
                graph.replay()
                torch.cuda.synchronize(device)
                stats = _compare(captured, expected)
                result["cuda_graph"].append(
                    {"rows": rows, "pattern": pattern, **stats}
                )
                del expected
        finally:
            graph.reset()
        del captured, graph, x

    for rows in (8, 16):
        x = inputs(rows, "normal")
        expected = model._project_context_kv(x, rows, 5, 8, 128)
        model._context_kv_proj = projection
        try:
            actual = model._project_context_kv(x, rows, 5, 8, 128)
        finally:
            model._context_kv_proj = None
        for label, observed, wanted in zip(("K", "V"), actual, expected, strict=True):
            stats = _compare(observed, wanted)
            result["integration"].append({"rows": rows, "tensor": label, **stats})
        # Follow production grouped K normalization and Ripple's NoPE restore.
        expected_k = model._normalize_context_k(expected[0])
        actual_k = model._normalize_context_k(actual[0])
        stats = _compare(actual_k, expected_k)
        result["integration"].append({"rows": rows, "tensor": "K_norm", **stats})
        positions = torch.arange(rows, device=device) + (131072 - rows)
        model._apply_context_rope(expected_k, positions)
        model._apply_context_rope(actual_k, positions)
        stats = _compare(actual_k, expected_k)
        result["integration"].append({"rows": rows, "tensor": "K_rope", **stats})
        del expected, actual, expected_k, actual_k, x
    torch.cuda.synchronize(device)
    result["passed"] = True
    return result
