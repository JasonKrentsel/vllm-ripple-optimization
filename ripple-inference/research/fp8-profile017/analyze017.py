"""Read-only, capture-specific attribution of017; roles are discovered afresh."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

sys.dont_write_bytecode = True
from baseline_trace_helpers import duration, stats, union  # noqa: E402

EXPECTED_SQLITE = "448346a47977d9b16e68cad7d24285f0801c05967eaa26045ae48a2257caf25b"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sqlite", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source_sha = hashlib.sha256(args.sqlite.read_bytes()).hexdigest()
    assert source_sha == EXPECTED_SQLITE, "This audited selection is specific to017"
    inv = json.loads(args.inventory.read_text("utf-8"))
    assert inv["input_sha256"] == source_sha
    graph_items = list(inv["graphs"].items())

    def count(graph, label):
        return graph["families_no_ownership"].get(label, {}).get("count", 0)

    targets = [(key, graph) for key, graph in graph_items
               if count(graph, "typed_nvfp4_gemm") == 160 * graph["launch_count"]
               and graph["launch_api_containing_nvtx"].get(
                   "execute_context_0(0)_generation_1(8)") == graph["launch_count"]]
    assert len(targets) == 1, "Target role ambiguous"
    target_id, target = targets[0]
    drafts = [(key, graph) for key, graph in graph_items if key != target_id
              and count(graph, "attention") == 5 * graph["launch_count"]
              and count(graph, "typed_fp8_gemm") == 36 * graph["launch_count"]]
    assert len(drafts) == 1, "Draft role ambiguous"
    draft_id, draft = drafts[0]
    order = draft["first_launch_order"]
    first_store = next(i for i, row in enumerate(order)
                       if row["family_no_ownership"] == "cache_store")
    assert first_store == 18
    assert all(row["family_no_ownership"] == "cache_store"
               for row in order[first_store:first_store + 5])
    # Exact observed pattern checked against the source before assigning roles.
    qkv_ordinals = [4, 6, 8, 10, 12]
    quant_ordinals = [3, 5, 7, 9, 11]
    assert all(order[i]["family_no_ownership"] == "typed_fp8_gemm"
               for i in qkv_ordinals)
    assert all("abs_amax_clamp" in order[i]["name"] for i in quant_ordinals)
    assert "rms_norm_kernel" in order[2]["name"]
    assert "CatArrayBatchedCopy" in order[13]["name"]
    assert "rms_norm_kernel" in order[15]["name"]
    assert "rotary_embedding_kernel" in order[17]["name"]
    assert len({order[i]["name"] for i in qkv_ordinals}) == 1
    selected = {
        "context_qkv_gemms": qkv_ordinals,
        "context_activation_quantizers": quant_ordinals,
        "context_stack_copy": [13],
        "plugin_replaceable_region": list(range(3, 14)),
        "auxiliary_fc_excluded": [0, 1],
        "context_norm_rope_cache_excluded": [2, *range(14, 23)],
    }
    db = sqlite3.connect(args.sqlite.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    tables = {r[0] for r in db.execute(
        "select name from sqlite_master where type='table'")}
    kernels = [dict(row) for row in db.execute(
        "select * from CUPTI_ACTIVITY_KIND_KERNEL order by start,end")]
    per_launch = defaultdict(list)
    for row in kernels:
        if row.get("graphId") is not None:
            per_launch[(row["graphId"], row["correlationId"])].append(row)
    target_starts = sorted(min(r["start"] for r in rows)
                           for (graph, _), rows in per_launch.items()
                           if graph == int(target_id))
    assert len(target_starts) == 16
    bounds = target_starts[0], target_starts[-1]
    window_ns = bounds[1] - bounds[0]
    all_activity = [(row["start"], row["end"]) for row in kernels]
    for table in ("CUPTI_ACTIVITY_KIND_MEMCPY", "CUPTI_ACTIVITY_KIND_MEMSET"):
        if table in tables:
            all_activity.extend((row[0], row[1]) for row in db.execute(
                "select start,end from " + table))
    results = {}
    for label, ordinals in selected.items():
        node_ids = {order[i]["graph_node_id"] for i in ordinals}
        rows = [row for row in kernels if row.get("graphId") == int(draft_id)
                and row["graphNodeId"] in node_ids]
        counts = Counter(row["graphNodeId"] for row in rows)
        assert set(counts.values()) == {16}
        clipped = [(max(bounds[0], r["start"]), min(bounds[1], r["end"]))
                   for r in rows if r["end"] > bounds[0] and r["start"] < bounds[1]]
        assert len(clipped) == 15 * len(ordinals)
        merged = union(clipped)
        by_launch = defaultdict(list)
        for row in rows:
            by_launch[row["correlationId"]].append(row)
        envelopes = [(min(r["start"] for r in group),
                      max(r["end"] for r in group))
                     for group in by_launch.values()]
        results[label] = {
            "first_launch_ordinals": ordinals,
            "graph_node_ids": sorted(node_ids),
            "all_capture_events": len(rows), "window_events": len(clipped),
            "stream_ids": sorted({r["streamId"] for r in rows}),
            "window_duration_sum_ns": duration(clipped),
            "window_duration_union_ns": duration(merged),
            "window_envelope_union_ns": duration(union(envelopes, bounds)),
            "window_fraction": duration(merged) / window_ns,
            "mean_work_per_complete_cycle_us": duration(merged) / 15 / 1000,
            "all_capture_per_launch_envelope": stats([b-a for a, b in envelopes]),
            "all_capture_per_node": {
                str(node): stats([r["end"]-r["start"] for r in rows
                                  if r["graphNodeId"] == node])
                for node in sorted(node_ids)
            },
        }
    scope = results["plugin_replaceable_region"]
    fraction = scope["window_fraction"]
    envelope_fraction = scope["window_envelope_union_ns"] / window_ns
    role_summaries = {}
    for role, graph_id, graph in (("target", int(target_id), target),
                                  ("draft", int(draft_id), draft)):
        rows = [r for r in kernels if r.get("graphId") == graph_id]
        groups = [v for (g, _), v in per_launch.items() if g == graph_id]
        role_summaries[role] = {
            "graph_id_discovered": graph_id,
            "launch_count": len(groups),
            "kernel_counts_per_launch": dict(Counter(map(len, groups))),
            "families": graph["families_no_ownership"],
            "graph_envelopes_ns": stats([
                max(r["end"] for r in group)-min(r["start"] for r in group)
                for group in groups]),
            "window_kernel_union_ns": duration(union(
                [(r["start"], r["end"]) for r in rows], bounds)),
        }
    output = {
        "sqlite_sha256": source_sha,
        "inventory_canonical_sha256": hashlib.sha256(
            json.dumps(inv, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "trace_only": True, "speed_ranking_eligible": False,
        "decision": "DEFER_SHORT_C1_DECODE_PLUGIN_TRIAL",
        "roles": role_summaries,
        "window": {"start_ns": bounds[0], "end_ns": bounds[1],
                   "duration_ns": window_ns, "complete_cycles": 15,
                   "cycle_mean_ms": window_ns / 15 / 1e6,
                   "visible_activity_union_ns": duration(union(all_activity, bounds))},
        "selected_scopes": results,
        "optimistic_bounds": {
            "delete_all_selected_kernel_work_speedup": 1 / (1-fraction),
            "delete_entire_selected_envelope_speedup": 1 / (1-envelope_fraction),
            "assume_sixfold_scope_speedup": 1 / (1-fraction+fraction/6),
            "interpretation": (
                "Amdahl illustrations at fixed acceptance and other work; "
                "not expected or measured TPS gains"
            ),
        },
        "selected_node_names": [{k: row[k] for k in
                                 ("ordinal_zero_based", "graph_node_id", "name",
                                  "grid", "block", "stream_id")}
                                for row in order[:32]],
        "same_qkv_symbol_occurs_elsewhere": any(
            row["name"] == order[4]["name"] for row in order[23:]),
        "export_metadata": dict(db.execute("select name,value from META_DATA_EXPORT")),
        "diagnostics": [dict(r) for r in db.execute(
            "select * from DIAGNOSTIC_EVENT where severity>1")],
        "limits": [
            "Source/order attribution; no recorded tensor M/N/K telemetry.",
            "Short-context C1 decode after512 output tokens, not long prefill or C2.",
            "Node tracing is diagnostic; clean timing establishes throughput gains.",
            "Scope is optimistic: replacement must still run one GEMM and quantizer.",
        ],
    }
    db.close()
    args.output.write_text(json.dumps(output, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    print(json.dumps({"window": output["window"], "scope": {
        k: scope[k] for k in ("window_duration_sum_ns", "window_duration_union_ns",
                              "window_envelope_union_ns", "window_fraction",
                              "mean_work_per_complete_cycle_us")},
        "bounds": output["optimistic_bounds"]}, indent=2))


if __name__ == "__main__":
    main()
