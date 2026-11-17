"""Create two isolated prefix-cache candidates. Standard-library CPU only."""
import ast
import difflib
import hashlib
import json
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
COMPAT=HERE.parent
WORKSPACE=COMPAT.parent.parent
BASE=COMPAT/'sglang-profile-001/baseline-bundle'
FP8=COMPAT/'draft-fp8-projection-audit/sglang-draft-fp8-001/bundle'
BASE_CONFIG=WORKSPACE/'outputs/ripple-inference/results/baseline-sglang-dflash-fp8kv-003/config.json'


def sha(data): return hashlib.sha256(data).hexdigest()
def json_bytes(obj): return (json.dumps(obj,indent=2)+'\n').encode()
def save(path,data):
    if path.exists() and path.read_bytes()!=data: raise RuntimeError(f'Refusing different existing bytes: {path}')
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists(): path.write_bytes(data)


def make_args(data,fraction):
    function=next(n for n in ast.parse(data.decode()).body
                  if isinstance(n,ast.FunctionDef) and n.name=='make_argv')
    ns={'ROOT':PurePosixPath('/same-normalized-bundle')}
    exec(compile(ast.Module(body=[function],type_ignores=[]),'<argv only>','exec'),ns)
    a=SimpleNamespace(target=PurePosixPath('/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4'),
        draft=PurePosixPath('/workspace/models/ricursiveAI/Ripple-65B-Preview-DFlash2'),
        port=31000,max_running_requests=3,chunked_prefill_size=1024,
        mem_fraction_static=fraction,graphs=True,no_speculation=False,
        draft_kv_cache_dtype='fp8_e4m3',draft_tokens=8)
    return ns['make_argv'](a)


def flags(argv):
    result={};current=None
    for item in argv:
        if item.startswith('--'):
            assert item not in result
            current=item;result[current]=[]
        else: result[current].append(item)
    return result


def main():
    sources=[
        ('candidate-sglang-prefix-bf16-001',BASE,'bf16-bundle',.64,
         '72f2c1cbc6aded3fffebb07fc27300995761f43f1955effa58e0c41241abc3cd','unquant'),
        ('candidate-sglang-prefix-fp8-001',FP8,'fp8-bundle',.62,
         '28e8984d39f3989a8698742f01b86a5a941031c0dfa39aefb03e035578c18514','w8a8_fp8'),
    ]
    reports=[]
    for run_id,source,bundle,fraction,expected_sha,draft_quant in sources:
        original=(source/'serve_redhat.py').read_bytes();assert sha(original)==expected_sha
        needle=b'"--disable-radix-cache",'
        replacement=b'"--swa-full-tokens-ratio", "0.032",'
        assert original.count(needle)==1
        candidate=original.replace(needle,replacement)
        compile(candidate,'serve_redhat.py','exec')
        save(HERE/bundle/'serve_redhat.py',candidate)
        provenance=json.loads((source/'source-manifest.json').read_bytes())
        for item in provenance['vendor_files']:
            data=(source/item['file']).read_bytes();assert sha(data)==item['sha256']
            save(HERE/bundle/item['file'],data)
        save(HERE/bundle/'source-manifest.json',(source/'source-manifest.json').read_bytes())
        cfg=json.loads(BASE_CONFIG.read_bytes());cfg['run_id']=run_id
        cfg['hypothesis']='UNVERIFIED local-radix candidate; ratio0.032. Separate cache experiment; no compile addition. Resolved full262400/SWA8396 and whole-device70GB gates required.'
        cfg['command'][1]=f'/workspace/ripple-opt/sglang-prefix-candidates-v001/{bundle}/serve_redhat.py'
        index=cfg['command'].index('--mem-fraction-static')+1
        cfg['command'][index]=str(fraction)
        cfg['qualification_gates']={
            'runtime_validated':False,'target_quantization':'compressed-tensors mixed FP8/NVFP4',
            'draft_linear_quantization':draft_quant,'target_and_draft_kv':'fp8_e4m3',
            'expected_tree_cache':'UnifiedRadixCache (FULL+SWA)',
            'required_resolved_full_tokens':262400,'expected_resolved_swa_tokens':8396,
            'full_token_cap_is_not_an_allocation_guarantee':True,
            'max_whole_device_bytes':70000000000,
            'must_repeat_two_independent_near128K_capacity':True,
            'must_observe_warm_cached_token_hits_and_valid_speculation':True,
        }
        save(HERE/(run_id+'.json'),json_bytes(cfg))
        old=make_args(original,.62);new=make_args(candidate,fraction)
        oldflags,newflags=flags(old),flags(new)
        differences={k:{'before':oldflags.get(k),'after':newflags.get(k)}
                     for k in sorted(oldflags.keys()|newflags.keys()) if oldflags.get(k)!=newflags.get(k)}
        required={'--disable-radix-cache','--swa-full-tokens-ratio'}
        if fraction!=.62: required.add('--mem-fraction-static')
        assert set(differences)==required
        assert newflags['--speculative-draft-model-quantization']==[draft_quant]
        assert newflags['--speculative-draft-kv-cache-dtype']==['fp8_e4m3']
        assert newflags['--max-total-tokens']==['262400']
        assert '--enable-torch-compile' not in newflags
        assert candidate.replace(replacement,needle)==original
        reports.append({'run_id':run_id,'source_wrapper_sha256':sha(original),
            'candidate_wrapper_sha256':sha(candidate),'config_sha256':sha(json_bytes(cfg)),
            'vendor_files_unchanged':True,'resolved_flag_differences':differences,
            'normalized_original_argv':old,'normalized_candidate_argv':new,
            'runtime_validated':False})
    save(HERE/'local-validation.json',json_bytes({'all_checks_passed':True,
        'torch_sglang_or_gpu_used':False,'candidates':reports}))
    print(json.dumps([{'run_id':r['run_id'],'wrapper_sha256':r['candidate_wrapper_sha256'],
        'config_sha256':r['config_sha256'],'diff':r['resolved_flag_differences']} for r in reports],indent=2))


if __name__=='__main__': main()
