"""Exercise exact pinned sizing method ASTs with CPU-only numeric stubs."""
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
EVIDENCE=HERE.parent/'evidence'
SOURCE=EVIDENCE/'sgl0519__python__sglang__srt__model_executor__pool_configurator.py'
CONFIG=EVIDENCE/'sgl0519__python__sglang__srt__mem_cache__kv_cache_configurator.py'


def extract_class(path,name,methods):
    source=ast.parse(path.read_bytes())
    cls=next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name==name)
    selected=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in methods]
    assert {n.name for n in selected}==set(methods)
    return ast.ClassDef(name=name,bases=[],keywords=[],body=selected,decorator_list=[])


def main():
    code=ast.fix_missing_locations(ast.Module(body=[
        extract_class(SOURCE,'HybridSWAPoolConfigurator',['_solve_pool_sizes','calculate_pool_sizes']),
        extract_class(SOURCE,'SWAChunkCapPoolConfigurator',['calculate_pool_sizes']),
    ],type_ignores=[]))
    ns={'MemoryPoolConfig':lambda **kw:SimpleNamespace(**kw),
        'logger':SimpleNamespace(info=lambda *a,**k:None),
        'ceil_align':lambda n,p:((n+p-1)//p)*p}
    exec(compile(code,'<isolated pinned sizing methods>','exec'),ns)
    pre_gib,free_gib=94.24,45.55
    def budget(fraction):return int((free_gib-pre_gib*(1-fraction))*2**30)
    def hybrid(ratio,fraction):
        c=ns['HybridSWAPoolConfigurator']()
        c._full_layers_num=16;c._swa_full_tokens_ratio=ratio
        c._sliding_window_size=1023;c._page_size=1
        c._cell_size=32768+131072*ratio+10240
        raw=c.calculate_pool_sizes(budget(fraction),1)
        final=c._solve_pool_sizes(min(raw.max_total_num_tokens,262400),1)
        return {'fraction':fraction,'ratio':ratio,'budget_bytes_estimate':budget(fraction),
            'bytes_per_full_token_coefficient':c._cell_size,
            'profiled_full_tokens':raw.max_total_num_tokens,
            'capped_full_tokens':final.full_max_total_num_tokens,
            'capped_swa_tokens':final.swa_max_total_num_tokens,
            'meets_262400_sizing_gate':final.full_max_total_num_tokens>=262400}
    base=ns['SWAChunkCapPoolConfigurator']();base._swa_cap=8241
    base._swa_per_token=2048;base._swa_layers_num=64;base._draft_swa_layers_num=0
    base._full_per_token=2048;base._full_layers_num=16;base._draft_full_layers_num=0
    base._draft_swa_full_layers_num=0
    raw=base.calculate_pool_sizes(budget(.62),1)
    default=hybrid(.8,.62);too_small=hybrid(.032,.62);proposal=hybrid(.032,.64)
    assert raw.max_total_num_tokens>=262400
    assert not default['meets_262400_sizing_gate']
    assert not too_small['meets_262400_sizing_gate']
    assert proposal['capped_full_tokens']==262400 and proposal['capped_swa_tokens']==8396
    required=262400*(32768+131072*.032+10240)
    result={'all_checks_passed':True,'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'budget_caller_sha256':hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
        'basis':'Synthetic CPU inputs estimated from rounded003 memory logs; not runtime readback',
        'chunk_cap_profiled_full_tokens_at062':raw.max_total_num_tokens,
        'default_radix':default,'radix032_fraction062':too_small,'radix032_fraction064':proposal,
        'required_budget_for262400_bytes':required,
        'minimum_fraction_estimate':1-(free_gib-required/2**30)/pre_gib,
        'fp8_weight_candidate_budget':'Unknown until runtime; no guessed weight savings applied',
        'gpu_or_torch_used':False}
    with (HERE/'pool-budget-source-check.json').open('x') as f:json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
