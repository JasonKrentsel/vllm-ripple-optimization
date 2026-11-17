"""Read-only Nsight SQLite interval analysis; graph envelopes are not kernel busy time."""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import statistics


def union(intervals, bounds=None):
    items = []
    for a, b in intervals:
        if bounds:
            a, b = max(a, bounds[0]), min(b, bounds[1])
        if b > a:
            items.append((a, b))
    merged = []
    for a, b in sorted(items):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


def duration(intervals):
    return sum(b - a for a, b in intervals)


def gaps(merged, bounds):
    out, last = [], bounds[0]
    for a, b in merged:
        if a > last:
            out.append((last, a))
        last = max(last, b)
    if last < bounds[1]:
        out.append((last, bounds[1]))
    return out


def stats(values):
    values = sorted(values)
    if not values:
        return {"count": 0}
    return dict(count=len(values), sum_ns=sum(values), min_ns=values[0],
                median_ns=statistics.median(values), mean_ns=statistics.mean(values),
                p95_nearest_rank_ns=values[math.ceil(len(values) * .95) - 1], max_ns=values[-1])


def classify(name, graph):
    # Semantic ownership is inferred from the pinned mixed checkpoint and graph composition.
    if graph == 977:
        if 'cutlass::device_kernel' in name and 'float_e2m1_t' in name:
            return 'target_nvfp4_mlp_gemm'
        if 'cutlass::device_kernel' in name and 'float_e4m3_t' in name:
            return 'target_fp8_attention_projection_gemm'
        if name.startswith('kernel_mha('):
            return 'target_attention'
        if 'cvt_fp16_to_fp4' in name or 'scaled_fp4_quant' in name:
            return 'target_nvfp4_quantization_fused_or_standalone'
        if 'reshape_and_cache' in name:
            return 'target_kv_store'
        return 'target_other_fused_norm_elementwise_or_unknown'
    if graph == 983:
        if name.startswith('nvjet_') or 'cublasLt::splitKreduce' in name:
            return 'draft_bf16_gemm_or_splitk_reduce'
        if 'flash_fwd' in name:
            return 'draft_attention'
        if '_dflash2_grouped_conv' in name or 'RadixTopK' in name:
            return 'draft_selector_identifiable_subset'
        return 'draft_other_or_unknown'
    if name.startswith('nvjet_'):
        return 'outside_graph_gemm_probable_target_lm_head'
    return 'outside_graph_other'


def analyze(path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    strings = dict(db.execute('select id,value from StringIds'))
    rows = {}
    for kind in ('KERNEL', 'MEMCPY', 'MEMSET', 'GRAPH_TRACE'):
        table = 'CUPTI_ACTIVITY_KIND_' + kind
        rows[kind] = [dict(x) for x in db.execute('select * from ' + table)] if table in tables else []
    devices = sorted({x['deviceId'] for records in rows.values() for x in records})
    if devices != [0]:
        raise ValueError(f'This report expects one GPU device0, got {devices}; do not sum devices.')
    runtimes = [dict(r) for r in db.execute('select * from CUPTI_ACTIVITY_KIND_RUNTIME')]
    runtime_by_correlation = {r['correlationId']: r for r in runtimes}
    nvtx = [dict(r) for r in db.execute('select * from NVTX_EVENTS')]
    all_intervals = [(r['start'], r['end']) for records in rows.values() for r in records]
    extent = (min(a for a, b in all_intervals), max(b for a, b in all_intervals))
    kernel_intervals = [(x['start'], x['end']) for x in rows['KERNEL']]
    visible_intervals = [(x['start'], x['end']) for kind in ('KERNEL','MEMCPY','MEMSET') for x in rows[kind]]
    graph_intervals = [(x['start'], x['end']) for x in rows['GRAPH_TRACE']]
    graph_groups = collections.defaultdict(list)
    if rows['GRAPH_TRACE']:
        for r in rows['GRAPH_TRACE']:
            graph_groups[r['graphExecId']].append(r)
    else:
        by_launch = collections.defaultdict(list)
        for r in rows['KERNEL']:
            if r['graphId'] is not None:
                by_launch[(r['graphId'],r['correlationId'])].append(r)
        for (graph, corr), entries in by_launch.items():
            graph_groups[graph].append(dict(start=min(r['start'] for r in entries),
                                           end=max(r['end'] for r in entries), correlationId=corr))
    windows = {'first_to_last_gpu_activity': extent}
    if 977 in graph_groups and len(graph_groups[977]) > 1:
        target_starts = sorted(r['start'] for r in graph_groups[977])
        windows['complete_target_start_cycles'] = (target_starts[0],target_starts[-1])
    window_reports = {}
    for label, bounds in windows.items():
        visible = union(visible_intervals, bounds)
        envelope = union(visible_intervals + graph_intervals, bounds)
        empty = gaps(envelope,bounds)
        window_reports[label] = dict(bounds_ns=bounds, duration_ns=bounds[1]-bounds[0],
            visible_kernel_union_ns=duration(union(kernel_intervals,bounds)),
            visible_kernel_copy_memset_union_ns=duration(visible),
            graph_envelope_union_ns=duration(union(graph_intervals,bounds)),
            graph_envelopes_plus_visible_activity_union_ns=duration(envelope),
            no_recorded_activity_gaps=stats([b-a for a,b in empty]),
            top_no_recorded_activity_gaps_ns=sorted(empty,key=lambda x:x[1]-x[0],reverse=True)[:12])
    graphs = {}
    for graph, entries in sorted(graph_groups.items()):
        entries.sort(key=lambda x:x['start'])
        launch_apis = [runtime_by_correlation[e['correlationId']] for e in entries]
        within_nvtx = sum(any(n['globalTid']==r['globalTid'] and n['start']<=r['start'] and n['end'] is not None and r['end']<=n['end']
                             for n in nvtx) for r in launch_apis)
        graphs[str(graph)] = dict(envelope_kind='CUPTI graph envelope' if rows['GRAPH_TRACE'] else 'first-to-last kernel per graph launch',
            envelope_durations=stats([r['end']-r['start'] for r in entries]),
            gpu_start_minus_host_launch_api_end=stats([r['start']-a['end'] for r,a in zip(entries,launch_apis)]),
            host_launch_api_durations=stats([r['end']-r['start'] for r in launch_apis]),
            host_launch_apis_inside_nvtx_ranges=within_nvtx,
            launch_intervals=entries)
    categories = collections.defaultdict(list)
    kernels_by_name = collections.defaultdict(list)
    for r in rows['KERNEL']:
        name = strings[r['demangledName']]
        categories[classify(name,r.get('graphId'))].append(r)
        kernels_by_name[(r.get('graphId'),name)].append(r)
    category_summary = {}
    for name, entries in categories.items():
        category_summary[name] = dict(instances=len(entries),sum_ns=sum(r['end']-r['start'] for r in entries),
             union_ns=duration(union([(r['start'],r['end']) for r in entries])))
    api_groups=collections.defaultdict(list)
    for r in runtimes:api_groups[strings[r['nameId']]].append((r['start'],r['end']))
    out = dict(input_path=path.as_posix(),input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        trace_only=True,speed_ranking_eligible=False,
        graph_nodes_hidden=bool(rows['GRAPH_TRACE']),
        activity_counts={k:len(v) for k,v in rows.items()},windows=window_reports,
        graphs=graphs,kernel_categories=category_summary,
        top_kernel_names=[dict(graph_id=g,name=n,instances=len(entries),sum_ns=sum(r['end']-r['start'] for r in entries))
           for (g,n),entries in sorted(kernels_by_name.items(),key=lambda kv:sum(x['end']-x['start'] for x in kv[1]),reverse=True)[:24]],
        api_durations={k:stats([b-a for a,b in v]) for k,v in api_groups.items()},
        diagnostics=[dict(r) for r in db.execute('select * from DIAGNOSTIC_EVENT where severity>1')],
        export_metadata=dict(db.execute('select name,value from META_DATA_EXPORT')),
        capture_metadata=dict(db.execute('select name,value from META_DATA_CAPTURE')),
        limitations=['Graph-mode envelopes include unobserved inter-node gaps, so their union is not exact kernel busy time.',
            'Runtime API sums include waits concurrent with GPU work; never add them to GPU time.',
            'No-recorded-activity gaps do not by themselves establish a CPU bottleneck.',
            'Node tracing adds overhead; kernel attribution is diagnostic, not an unprofiled speed result.',
            'Semantic category mapping is specific to the observed 977 target/983 draft graphs, pinned checkpoint and source.',
            'Selector category is an identifiable subset; fused kernels and generic draft GEMMs can include selector work.'])
    db.close()
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('sqlite',type=Path);ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();result=analyze(args.sqlite)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('activity_counts','windows','kernel_categories')},indent=2))
