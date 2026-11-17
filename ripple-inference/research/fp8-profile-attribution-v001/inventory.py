"""Read-only graph/node inventory; no automatic model-operation attribution."""

import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys


def family(name):
    if "cutlass::device_kernel" in name and "float_e2m1_t" in name:
        return "typed_nvfp4_gemm"
    if "cutlass::device_kernel" in name and "float_e4m3_t" in name:
        return "typed_fp8_gemm"
    if name.startswith("nvjet_") or "cublasLt::splitKreduce" in name:
        return "opaque_gemm_or_reduction"
    if "reshape_and_cache" in name:
        return "cache_store"
    if "flash_fwd" in name or name.startswith("kernel_mha("):
        return "attention"
    return "other_unattributed"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sqlite", type=Path)
    parser.add_argument("--existing-analyzer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("trace_helpers", args.existing_analyzer)
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    db = sqlite3.connect(args.sqlite.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    tables = {r[0] for r in db.execute(
        "select name from sqlite_master where type='table'"
    )}
    strings = dict(db.execute("select id,value from StringIds"))
    kernels = [dict(r) for r in db.execute(
        "select * from CUPTI_ACTIVITY_KIND_KERNEL order by start,end"
    )]
    runtime = [dict(r) for r in db.execute("select * from CUPTI_ACTIVITY_KIND_RUNTIME")]
    runtime_by_correlation = defaultdict(list)
    for row in runtime:
        runtime_by_correlation[row["correlationId"]].append(row)
    nvtx = [dict(r) for r in db.execute("select * from NVTX_EVENTS")]
    groups = defaultdict(lambda: defaultdict(list))
    graph_workers = set()
    for row in kernels:
        if row.get("graphId") is not None:
            graph_workers.add((row["deviceId"], row["globalPid"]))
            key = (row["globalPid"], row["correlationId"])
            groups[row["graphId"]][key].append(row)
    if len(graph_workers) > 1:
        raise RuntimeError("Inventory expects one GPU/worker with CUDA graph nodes")
    graphs = {}
    for graph_id, launches in groups.items():
        ordered = sorted(launches.values(), key=lambda rows: rows[0]["start"])
        first = ordered[0]
        nodes = defaultdict(list)
        for rows in ordered:
            for row in rows:
                nodes[row.get("graphNodeId")].append(row)
        launch_nvtx = Counter()
        for rows in ordered:
            apis = runtime_by_correlation[rows[0]["correlationId"]]
            for api in apis:
                # Nsight globalTid has its thread-id component in the low24 bits.
                if api["globalTid"] & ~0xFFFFFF != rows[0]["globalPid"]:
                    continue
                for event in nvtx:
                    if (event["globalTid"] == api["globalTid"]
                            and event["start"] <= api["start"]
                            and event["end"] is not None
                            and api["end"] <= event["end"]):
                        label = event["text"] or strings.get(event["textId"], "")
                        launch_nvtx[label] += 1
        by_family = defaultdict(list)
        for rows in ordered:
            for row in rows:
                by_family[family(strings[row["demangledName"]])].append(row)
        node_order = []
        for ordinal, row in enumerate(first):
            same_node = nodes[row.get("graphNodeId")]
            node_order.append({
                "ordinal_zero_based": ordinal,
                "graph_node_id": row.get("graphNodeId"),
                "name": strings[row["demangledName"]],
                "family_no_ownership": family(strings[row["demangledName"]]),
                "grid": [row[x] for x in ("gridX", "gridY", "gridZ")],
                "block": [row[x] for x in ("blockX", "blockY", "blockZ")],
                "stream_id": row["streamId"],
                "first_relative_start_ns": row["start"] - first[0]["start"],
                "first_duration_ns": row["end"] - row["start"],
                "all_occurrence_durations": helpers.stats(
                    [r["end"] - r["start"] for r in same_node]),
            })
        graph_rows = [row for rows in ordered for row in rows]
        graphs[str(graph_id)] = {
            "launch_count": len(ordered),
            "kernel_counts_per_launch": dict(Counter(map(len, ordered))),
            "launch_api_containing_nvtx": dict(launch_nvtx),
            "first_launch_correlation": first[0]["correlationId"],
            "graph_kernel_duration_sum_ns": sum(
                r["end"] - r["start"] for r in graph_rows),
            "graph_kernel_interval_union_ns": helpers.duration(helpers.union(
                [(r["start"], r["end"]) for r in graph_rows])),
            "families_no_ownership": {
                label: {"count": len(rows),
                        "sum_ns": sum(r["end"] - r["start"] for r in rows)}
                for label, rows in by_family.items()
            },
            "first_launch_order": node_order,
        }
    schemas = {name: [r[1] for r in db.execute("pragma table_info(" + name + ")")]
               for name in tables if any(text in name for text in
                                         ("KERNEL", "NVTX", "RUNTIME", "GRAPH"))}
    output = {
        "input_sha256": hashlib.sha256(args.sqlite.read_bytes()).hexdigest(),
        "analyzer_sha256": hashlib.sha256(args.existing_analyzer.read_bytes()).hexdigest(),
        "schema": schemas,
        "nvtx_labels": sorted({r["text"] or strings.get(r["textId"], "")
                               for r in nvtx}),
        "graph_envelopes_present": "CUPTI_ACTIVITY_KIND_GRAPH_TRACE" in tables,
        "graphs": graphs,
        "limitations": [
            "No tensor M/N/K values are inferred from names or launch grids.",
            "No graph role or model operation is assigned automatically.",
            "First-launch temporal order is not a DAG dependency proof.",
            "Node identities and graph IDs are local to this trace.",
            "Duration sums are not wall time or throughput denominators.",
            "Existing analyzer reused only for stats and interval union.",
        ],
    }
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"graphs": {key: {k: value[k] for k in
                       ("launch_count", "kernel_counts_per_launch",
                        "launch_api_containing_nvtx", "families_no_ownership")}
                       for key, value in graphs.items()},
                      "nvtx_labels": output["nvtx_labels"]}, indent=2))


if __name__ == "__main__":
    main()
