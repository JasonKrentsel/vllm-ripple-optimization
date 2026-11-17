"""Same-window017 categories using roles already proven in attribution.json."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

sys.dont_write_bytecode = True
from baseline_trace_helpers import duration, union  # noqa: E402


def category(name, graph, target, draft):
    if graph == target:
        if "cutlass::device_kernel" in name and "float_e2m1_t" in name:
            return "target_nvfp4_mlp_gemm"
        if "cutlass::device_kernel" in name and "float_e4m3_t" in name:
            return "target_fp8_projection_gemm"
        if name.startswith("kernel_mha("):
            return "target_attention"
        if "cvt_fp16_to_fp4" in name or "scaled_fp4_quant" in name:
            return "target_fp4_quantization_fused_or_standalone"
        if "reshape_and_cache" in name:
            return "target_kv_store"
        return "target_other_unresolved"
    if graph == draft:
        if "cutlass::device_kernel" in name and "float_e4m3_t" in name:
            return "draft_fp8_gemms_including_context"
        if name.startswith("nvjet_") or "cublasLt::splitKreduce" in name:
            return "draft_opaque_gemm_and_reduction"
        if "flash_fwd" in name:
            return "draft_attention"
        if "reshape_and_cache" in name:
            return "draft_kv_store"
        return "draft_other_unresolved"
    if name.startswith("nvjet_"):
        return "outside_graph_opaque_gemm_probable_target_lm_head"
    return "outside_graph_other"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sqlite", type=Path)
    parser.add_argument("attribution", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    attr = json.loads(args.attribution.read_text("utf-8"))
    assert hashlib.sha256(args.sqlite.read_bytes()).hexdigest() == attr["sqlite_sha256"]
    target = attr["roles"]["target"]["graph_id_discovered"]
    draft = attr["roles"]["draft"]["graph_id_discovered"]
    bounds = attr["window"]["start_ns"], attr["window"]["end_ns"]
    window_ns = bounds[1] - bounds[0]
    db = sqlite3.connect(args.sqlite.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    strings = dict(db.execute("select id,value from StringIds"))
    grouped = defaultdict(list)
    for row in db.execute("select * from CUPTI_ACTIVITY_KIND_KERNEL"):
        a, b = max(bounds[0], row["start"]), min(bounds[1], row["end"])
        if b <= a:
            continue
        label = category(strings[row["demangledName"]], row["graphId"], target, draft)
        grouped[label].append((a, b))
    db.close()
    result = {}
    for label, spans in sorted(grouped.items(), key=lambda item: -duration(item[1])):
        total = duration(spans)
        active = duration(union(spans))
        fraction = active / window_ns
        result[label] = {
            "events": len(spans), "sum_ns": total, "union_ns": active,
            "mean_kernel_work_per_cycle_ms": total / 15 / 1e6,
            "cycle_fraction_union": fraction,
            "kernel_speedup_needed_for_3pct_cycle_speedup":
                fraction / (fraction - (1 - 1 / 1.03))
                if fraction > (1 - 1 / 1.03) else None,
        }
    output = {"sqlite_sha256": attr["sqlite_sha256"], "window": attr["window"],
              "categories": result,
              "no_recorded_activity_fraction": 1 -
                  attr["window"]["visible_activity_union_ns"] / window_ns,
              "limits": [
                  "Graph roles/source inference as in attribution.json.",
                  "Category sums may overlap across streams; do not sum as wall time.",
                  "Unobserved activity fraction is not proof of CPU overhead.",
                  "Amdahl column holds accepted tokens/cycle and all other work fixed.",
              ]}
    args.output.write_text(json.dumps(output, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    print(json.dumps({key: {"cycle_ms": value["mean_kernel_work_per_cycle_ms"],
                            "cycle_pct": value["cycle_fraction_union"] * 100}
                      for key, value in result.items()}, indent=2))


if __name__ == "__main__":
    main()
