#!/usr/bin/env python3
"""Metadata-only installed-environment check; no model load or tensor allocation.

Run by the primary inside the isolated SGLang environment, passing target/config.json.
The compatibility agent compiled this helper but did not execute its dependency imports.
"""
import argparse
import importlib.metadata
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config", type=Path)
    p.add_argument("--sglang-parser", action="store_true")
    a = p.parse_args()
    version = importlib.metadata.version("compressed-tensors")
    if version != "0.18.0":
        raise RuntimeError(f"Expected compressed-tensors0.18.0, found{version}")
    from compressed_tensors.quantization import QuantizationArgs
    cfg = json.loads(a.config.read_text())["quantization_config"]
    parsed = {}
    for group_name, group in cfg["config_groups"].items():
        parsed[group_name] = {"format": group["format"], "targets": group["targets"]}
        for role in ("weights", "input_activations"):
            parsed[group_name][role] = QuantizationArgs.model_validate(group[role]).model_dump(mode="json")
    result = {"compressed_tensors_version": version, "exporter_version": cfg.get("version"),
              "quantization_args_parse": "passed", "parsed": parsed}
    if a.sglang_parser:
        from sglang.srt.layers.quantization.compressed_tensors.compressed_tensors import CompressedTensorsConfig
        q = CompressedTensorsConfig.from_config(cfg)
        result["sglang_config_parse"] = "passed"
        result["sglang_targets"] = list(q.target_scheme_map)
        result["sglang_formats"] = {k: v.get("format") for k, v in q.target_scheme_map.items()}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
