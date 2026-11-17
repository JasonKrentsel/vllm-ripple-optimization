"""Bind the frozen agentic reader to the saved per-run controller metadata."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main():
    matrix = read(HERE / "comparison-002/analysis.json")
    agentic = read(HERE / "agentic-bound-inputs/report.json")
    assert all(run["status"] == "archived" and not run["issues"] for run in agentic["runs"])
    assert all(comparison["status"] == "matched_benchmark_controls" for comparison in agentic["comparisons"])
    rows = []
    for name, inputs in zip(matrix["roots"], matrix["server_inputs"]):
        root, input_path = Path(name), Path(inputs["path"])
        controller = read(root / "agentic-controller-001/summary.json")
        launch = read(root / "agentic-launch.json")
        assert controller["completed"] is True and controller["gpu_uuid"] == matrix["same_gpu_uuid"]
        assert controller["input_binding_sha256"][input_path.name] == sha(input_path) == inputs["sha256"]
        assert controller["input_binding_sha256"]["config.json"] == sha(root / "config.json")
        assert launch["controller_sha256"] == controller["controller_sha256"]
        assert controller["state_before"]["phase"] == "ready" and controller["state_before"]["run_id"] == root.name
        for run in agentic["runs"]:
            if Path(run["root"]) != root:
                continue
            for response_path in Path(run["stage"]).rglob("response.json"):
                metrics = read(response_path)["metrics"]
                assert launch["started_unix"] <= metrics["wall_started_unix"] < metrics["wall_finished_unix"] <= controller["finished_unix"]
        rows.append({"run": root.name, "controller_input_binding_pass": True, "controller_sha256": controller["controller_sha256"],
                     "source_sha256": {name: sha(root / name) for name in ("agentic-launch.json", "agentic-controller-001/summary.json", "config.json")}})
    result = {"analysis_sha256": sha(__file__), "source_matrix_sha256": sha(HERE / "comparison-002/analysis.json"),
              "source_agentic_sha256": sha(HERE / "agentic-bound-inputs/report.json"), "bindings": rows,
              "scope": "Recorded controller metadata binds the same server input/config files checked by matrix model identity. No live process/weight rehash is claimed. Original failed tasks and category overlap gates are unchanged."}
    output = HERE / "AGENTIC-SERVER-BINDING.json"
    if output.exists():
        raise ValueError("Fresh binding output required")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"controller_bindings_pass": len(rows)}))


if __name__ == "__main__":
    main()
