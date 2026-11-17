"""Validate saved replay/capacity evidence and enumerate every archived cap."""
from analyze_b import HERE, REPO, dump, module, read, sha
import json
from pathlib import Path
import sys


def main():
    helper=module(Path(sys.argv[1]).resolve(),"supp_cache","dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579")
    replay=module(REPO/"resume-analysis-v001/replay_long_pair.py","supp_replay","b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177")
    capacity=module(REPO/"bench-v3-r2/capacity_evidence.py","supp_cap","f021bf2f86065029369f521d57d1ec4fa16efeebc205ca46a8e79b19fb20a87f")
    roots=list(map(Path,read(HERE/"analysis.json")["roots"]))
    runs=[]
    for root in roots:
        replay_checks=[]
        for folder in sorted(root.glob("replay128k-c2-0*")):
            s=read(folder/"summary.json")
            entry={"directory":folder.name,"summary_sha256":sha(folder/"summary.json"),"reported_pass":s["pass"],"warm_started":s.get("warm_started"),"original_error":s.get("error")}
            if s["pass"]:
                assert s["wrapper_sha256"]==sha(REPO/"resume-analysis-v001/replay_long_pair.py")
                snaps=[]
                for name in ("before-replay","after-replay","after-replay-settled"):
                    parsed=helper.parse_metrics((folder/"warm-cache-evidence"/(name+".prom")).read_text(),"vllm")
                    helper.require_idle(parsed,"vllm")
                    snaps.append((name,parsed))
                transitions=replay.checked_transitions(helper,snaps)
                deltas=helper.compare_counters(snaps[0][1],snaps[-1][1],"vllm")
                assert transitions==s["warm_counter_transitions"] and deltas==s["warm_counter_deltas"]
                starts=[helper.selected_values(v,("process_start_time_seconds",)) for _,v in snaps]
                assert all(starts) and all(v==starts[0] for v in starts)
                payloads=[]
                for phase in ("cold","warm"):
                    stage=folder/phase/"matrix003-reasoning-128k-c2"
                    group=read(stage/"summary.json")["groups"][0]
                    payloads.append([sha(stage/group["id"]/("request_"+str(i))/"request.json") for i in (0,1)])
                assert payloads[0]==payloads[1]
                entry.update(warm_counters_independently_pass=True,process_continuity=True,exact_cold_warm_payloads=True,counter_deltas=deltas,per_lane_cached_count_proof=s.get("both_lanes_reported_positive_cached_tokens"))
            replay_checks.append(entry)
        folder=root/"capacity"
        result=capacity.audit(read(folder/"summary.json"),[json.loads(l) for l in (folder/"telemetry.jsonl").read_text().splitlines() if l])
        assert result==read(folder/"capacity-evidence.json") and result["strict_sampled_overlap_gate_pass"]
        caps=[]
        for path in sorted(root.rglob("response.json")):
            response=read(path);metric=response.get("metrics",{})
            if metric.get("finish_reason")=="length":
                req=path.parent/"request.json"
                request=read(req) if req.is_file() else {}
                caps.append({"path":str(path.relative_to(root)),"response_sha256":sha(path),"completion_tokens":metric.get("completion_tokens"),"max_tokens":request.get("max_tokens"),"forced_capacity":str(path.relative_to(root)).replace("\\","/").startswith("capacity/"),"original_finish_reason":"length"})
        agentic=[]
        for stage in ("matrix003-agentic-tuning-c1","matrix003-agentic-tuning-c2"):
            q=read(root/stage/"summary.json")
            agentic.append({"stage":stage,"summary_sha256":sha(root/stage/"summary.json"),"original_pass":q["pass"],"success_count":q["success_count"],"task_count":q["task_count"],"note":"Original full task/tool gates preserved; While final-code replay is not a replay of the agentic trajectory."})
        runs.append({"run":root.name,"replay":replay_checks,"capacity_audit":result,"capacity_sources":{f:sha(folder/f) for f in ("summary.json","telemetry.jsonl","capacity-evidence.json")},"all_length_finish_responses":caps,"agentic_original":agentic})
    b=roots[1]
    originals=[]
    for trial in ("replay128k-c2-001","replay128k-c2-002"):
        stage=b/trial/"cold/matrix003-reasoning-128k-c2";group=read(stage/"summary.json")["groups"][0]
        originals.append([sha(stage/group["id"]/("request_"+str(i))/"request.json") for i in (0,1)])
    assert originals[0]==originals[1]
    dump(HERE/"supplement.json",{"source_sha256":sha(__file__),"runs":runs,"B004_first_repeat_cold_request_bytes_identical":True,"limits":"All length finishes retained. Capacity caps intentional; natural caps unqualified. Warm group counter proof does not supply per-lane cached counts."})
    print(json.dumps({"caps":[(r["run"],len(r["all_length_finish_responses"])) for r in runs],"capacity_recomputed":2,"first_repeat_identical":True}))


if __name__=="__main__":
    main()
