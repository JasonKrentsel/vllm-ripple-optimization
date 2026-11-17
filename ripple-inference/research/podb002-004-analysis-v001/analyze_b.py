"""Offline same-pod scheduling comparison; preserve failed trials and old gates."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def module(p, name, expected):
    assert sha(p) == expected
    sys.path.insert(0, str(p.parent))
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def dump(p, value):
    p.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--a", type=Path, required=True)
    p.add_argument("--b", type=Path, required=True)
    p.add_argument("--cache-helper", type=Path, required=True)
    args = p.parse_args()
    roots = [args.a.resolve(), args.b.resolve()]
    cmp = module(REPO / "speed-compare-v002/compare_speed.py", "b_compare", "bfbdd583c0289e9e0f4c8822e975a74d61e137a1c8482e574a3dbe02073fd103")
    strict = module(REPO / "bench-v3-r2/stream_speed.py", "b_strict", "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd")
    overlap = module(REPO / "research/agentic015016-analysis-v001/overlap_analysis.py", "b_overlap", "8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f")
    binder = module(REPO / "matrix-report-v001/report_matrix.py", "b_binder", "6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3")
    helper = module(args.cache_helper.resolve(), "b_cache", "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579")
    rows = []
    cases = [(s, "matrix003-"+s, "matrix003-"+s) for s in ("general-short-c1", "general-short-c2", "reasoning-short-c1", "coding-short-c1", "coding-short-c2")]
    cases += [("cold-first", "replay128k-c2-001/cold/matrix003-reasoning-128k-c2", "replay128k-c2-001/cold/matrix003-reasoning-128k-c2"),
              ("cold-repeat", "replay128k-c2-001/cold/matrix003-reasoning-128k-c2", "replay128k-c2-002/cold/matrix003-reasoning-128k-c2"),
              ("warm-repeat", "replay128k-c2-001/warm/matrix003-reasoning-128k-c2", "replay128k-c2-002/warm/matrix003-reasoning-128k-c2")]
    for label, ar, br in cases:
        stages = [roots[0]/ar, roots[1]/br]
        compared = cmp.compare(*map(str, stages), 1024, str(roots[0]/"inputs-manifest.json"), str(roots[1]/"inputs-manifest.json"), str(REPO/"environment/models.lock.json"))
        assert not compared["global_comparison_issues"], compared["global_comparison_issues"]
        dump(HERE/("compare-"+label+".json"), compared)
        pair = compared["pairs"][0]
        sides = []
        for i, (root, stage) in enumerate(zip(roots, stages)):
            group = read(stage/"summary.json")["groups"][0]
            hashes, checks, requests = [], [], []
            for lane in range(group["concurrency"]):
                d = stage/group["id"]/("request_"+str(lane))
                request, response = read(d/"request.json"), read(d/"response.json")
                usage = response["metrics"]["usage"]
                checked = strict.analyze_stream(d/"stream.jsonl", usage["completion_tokens"], 512, request["max_tokens"])
                assert not checked["counter_errors"] and checked["final_usage_reconciled"]
                hashes.append({"request":sha(d/"request.json"), "response":sha(d/"response.json"), "stream":sha(d/"stream.jsonl"),
                               "message_canonical":hashlib.sha256(json.dumps(response["message"],sort_keys=True,ensure_ascii=False).encode()).hexdigest()})
                checks.append({"strict_usage":True, "counter_errors":[], "raw_usage":usage})
                v=pair["requests"][lane][("a","b")[i]]
                requests.append({k:v[k] for k in ("quality","completion_tokens","prompt_tokens","truncated","finish_reason","primary_phase","primary_full","primary_first512","speculation")})
                requests[-1]["ttft_s"]=response["metrics"]["first_output_delta_s"]
            cache = binder.cache_evidence(stage,"vllm",sha(root/"inputs-manifest.json"),helper)
            sides.append({"run":root.name,"stage":str(stage),"requests":requests,"hashes":hashes,"strict_raw_checks":checks,"ordinary_cache_binding":cache,
                          "overlap":overlap.measure_pair(stage,strict) if group["concurrency"]==2 else None})
        identity=[{"request_bytes_equal":a["request"]==b["request"],"entire_message_equal":a["message_canonical"]==b["message_canonical"]} for a,b in zip(sides[0]["hashes"],sides[1]["hashes"])]
        assert all(v["request_bytes_equal"] for v in identity)
        rows.append({"label":label,"original_comparator_qualified":compared["all_pairs_qualified"],"aggregate":pair["phase_aggregate"],"original_qualified_ratio":pair["qualified_aggregate_phase_ratio_b_over_a"],"identity":identity,"sides":sides})
        print(json.dumps({"label":label,"original_qualified":compared["all_pairs_qualified"],"ratio":pair["qualified_aggregate_phase_ratio_b_over_a"]}),flush=True)
    cfgs=[read(root/"config.json") for root in roots]
    states=[]
    for root in roots:
        samples=[json.loads(l) for l in (root/"gpu-telemetry.jsonl").read_text().splitlines() if l]
        state=read(root/"state.json")
        assert max(s["used_bytes"] for s in samples)==state["sampled_peak_gpu_memory_bytes"]<70_000_000_000
        states.append({"state":state,"state_sha256":sha(root/"state.json"),"whole_telemetry_sha256":sha(root/"gpu-telemetry.jsonl"),"samples":len(samples)})
    dump(HERE/"analysis.json",{"analysis_sha256":sha(__file__),"roots":list(map(str,roots)),"cases":rows,"configs":cfgs,"environment_equal":cfgs[0]["env"]==cfgs[1]["env"],"whole_run_states":states,
                               "limit":"Original failed coding gates remain false; separately versioned While qualification required. Capped first cold remains unqualified; repeat retained without replacement. No universal default or held-out qualification."})


if __name__=="__main__":
    main()
