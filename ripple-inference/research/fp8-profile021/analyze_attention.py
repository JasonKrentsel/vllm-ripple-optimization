"""Trace-specific layer-order attribution; source inference, not tensor telemetry."""
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "trace_helpers", HERE.parent / "fp8-profile017/baseline_trace_helpers.py")
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
EXPECTED = {
    "017": "448346a47977d9b16e68cad7d24285f0801c05967eaa26045ae48a2257caf25b",
    "021": "ba57b922ea529ed1bd43e94b7414f6dd371bc4dc1ded5ae15243802cf9639f19",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("sqlite", type=Path)
    p.add_argument("inventory", type=Path)
    p.add_argument("--target-config", type=Path, required=True)
    p.add_argument("--draft-config", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    digest = hashlib.sha256(args.sqlite.read_bytes()).hexdigest()
    assert digest in EXPECTED.values()
    inv = json.loads(args.inventory.read_text())
    assert inv["input_sha256"] == digest
    target_config = json.loads(args.target_config.read_text())
    draft_config = json.loads(args.draft_config.read_text())
    target_types = target_config["hybrid_layer_pattern"]
    draft_types = draft_config["layer_types"]
    assert target_types == [1, 1, 1, 1, 0] * 16
    assert draft_types == ["sliding_attention"] * 4 + ["full_attention"]
    graphs = inv["graphs"]
    targets = [key for key, g in graphs.items()
               if g["families_no_ownership"].get("typed_nvfp4_gemm", {}).get("count")
               == 160 * g["launch_count"]
               and g["launch_api_containing_nvtx"].get(
                   "execute_context_0(0)_generation_1(8)") == g["launch_count"]]
    assert len(targets) == 1
    target = targets[0]
    drafts = [key for key, g in graphs.items() if key != target
              and g["families_no_ownership"].get("typed_fp8_gemm", {}).get("count")
              == 36 * g["launch_count"]
              and g["families_no_ownership"].get("attention", {}).get("count")
              == 5 * g["launch_count"]]
    assert len(drafts) == 1
    draft = drafts[0]
    labels, selected = {}, {}
    for role, graph_id, types in (("target", target, target_types),
                                  ("draft", draft, draft_types)):
        order = graphs[graph_id]["first_launch_order"]
        attention = [r for r in order if r["family_no_ownership"] == "attention"]
        stores = [r for r in order if r["family_no_ownership"] == "cache_store"]
        assert len(attention) == len(types)
        assert len(stores) == len(types) * (2 if role == "draft" else 1)
        if role == "draft":
            assert [r["ordinal_zero_based"] for r in stores[:5]] == list(range(18, 23))
        for i, row in enumerate(attention):
            kind = "full" if types[i] in (0, "full_attention") else "swa"
            labels[(int(graph_id), row["graph_node_id"])] = role + "_" + kind + "_attention"
            selected.setdefault(role + "_" + kind + "_attention", []).append({
                "layer": i, "node": row["graph_node_id"], "name": row["name"],
                "ordinal": row["ordinal_zero_based"]})
        for i, row in enumerate(stores):
            kind = "full" if types[i % len(types)] in (0, "full_attention") else "swa"
            labels[(int(graph_id), row["graph_node_id"])] = role + "_" + kind + "_kv_store"
    db = sqlite3.connect(args.sqlite.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    strings = dict(db.execute("select id,value from StringIds"))
    rows = [dict(row) for row in db.execute("select * from CUPTI_ACTIVITY_KIND_KERNEL")]
    groups = defaultdict(list)
    for row in rows:
        groups[(row["graphId"], row["correlationId"])].append(row)
    starts = sorted(min(r["start"] for r in group) for (g, _), group in groups.items()
                    if g == int(target))
    assert len(starts) == 16
    selected_counts = Counter((r["graphId"], r["graphNodeId"]) for r in rows
                              if (r["graphId"], r["graphNodeId"]) in labels)
    assert set(selected_counts.values()) == {16}
    bounds = starts[0], starts[-1]
    window_ns = bounds[1] - bounds[0]
    categorized = defaultdict(list)
    for row in rows:
        a, b = max(bounds[0], row["start"]), min(bounds[1], row["end"])
        if b <= a:
            continue
        graph = row["graphId"]
        role = "target" if graph == int(target) else "draft" if graph == int(draft) else "outside"
        name = strings[row["demangledName"]]
        label = labels.get((graph, row["graphNodeId"]))
        if label is None:
            if "cutlass::device_kernel" in name and "float_e2m1_t" in name:
                label = role + "_nvfp4_gemm"
            elif "cutlass::device_kernel" in name and "float_e4m3_t" in name:
                label = role + "_fp8_gemm"
            elif "splitkv_combine" in name or "SplitK" in name and "Attention" in name:
                label = role + "_attention_combine"
            elif name.startswith("nvjet_") or "cublasLt::splitKreduce" in name:
                label = role + "_opaque_gemm_reduction"
            else:
                label = role + "_other"
        categorized[label].append((a, b))
    all_spans = [(r["start"], r["end"]) for r in rows]
    tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    for table in ("CUPTI_ACTIVITY_KIND_MEMCPY", "CUPTI_ACTIVITY_KIND_MEMSET"):
        if table in tables:
            all_spans.extend(tuple(r) for r in db.execute("select start,end from " + table))
    result = {"sqlite_sha256": digest, "trace_only": True,
              "roles_discovered": {"target": int(target), "draft": int(draft)},
              "role_evidence": {key: {k: graphs[key][k] for k in (
                  "launch_count", "kernel_counts_per_launch", "launch_api_containing_nvtx",
                  "families_no_ownership")} for key in (target, draft)},
              "window": {"start_ns": bounds[0], "end_ns": bounds[1],
                         "duration_ns": window_ns, "complete_cycles": 15,
                         "mean_cycle_ms": window_ns / 15e6},
              "categories": {}, "attention_nodes_inferred_from_layer_order": selected,
              "every_selected_node_occurrences": 16,
              "separately_named_combine_kernels": sorted({strings[r["demangledName"]]
                  for r in rows if "combine" in strings[r["demangledName"]].lower()}),
              "no_recorded_activity_fraction": 1 - helpers.duration(
                  helpers.union(all_spans, bounds)) / window_ns,
              "model_config_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                                      for path in (args.target_config, args.draft_config)},
              "diagnostics": [dict(r) for r in db.execute(
                  "select * from DIAGNOSTIC_EVENT where severity>1")]}
    for label, spans in sorted(categorized.items()):
        covered = helpers.duration(helpers.union(spans))
        result["categories"][label] = {
            "events": len(spans), "duration_sum_ns": helpers.duration(spans),
            "duration_union_ns": covered, "cycle_fraction": covered / window_ns,
            "mean_work_per_cycle_ms": helpers.duration(spans) / 15e6}
    fraction = sum(result["categories"][key]["cycle_fraction"]
                   for key in ("draft_full_attention", "draft_swa_attention"))
    result["draft_attention_scope"] = {
        "fraction": fraction, "ideal_delete_speedup": 1 / (1 - fraction),
        "assume_2x_scope_speedup": 1 / (1 - fraction / 2),
        "scope_speedup_for_3pct_cycle_speedup": fraction / (fraction - (1 - 1 / 1.03))
        if fraction > 1 - 1 / 1.03 else None,
        "assumption": "Same accepted tokens/cycle and all other work fixed; not measured TPS"}
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"window": result["window"], "categories": result["categories"],
                      "draft_attention_scope": result["draft_attention_scope"]}, indent=2))


if __name__ == "__main__":
    main()
