"""Verify and materialize final source bytes without executing deployed code."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
WORKSPACE = next(p.parent for p in HERE.parents if p.name == 'outputs')
MANIFEST_SHA = '445bc3df2321643b648d265cfb0b7fde7539bec70a86fe3e2da54b16f77cd626'
ARCHIVE_SHA = 'ee72dc09c1a56de39bcdd6d153c602d80cfd27aca0a4d1ed5eedff7f8ebb8530'
LOCK_SHA = 'b9d0233eedafb765a32bfa86ea5eb5dfd103b106c6d1794ddd049774c30f50ad'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest_path = WORKSPACE / 'work/028-inputs-manifest.json'
    archive_path = WORKSPACE / 'work/028-inputs-snapshot.tar'
    helper_path = HERE.parents[1] / 'reproducibility/materialize-inputs-v001/materialize_run_inputs.py'
    assert sha(manifest_path) == MANIFEST_SHA
    assert sha(archive_path) == ARCHIVE_SHA
    assert sha(helper_path) == '2ecf57da1966fa5a4720615e15a16239af6f1481185d0e7e1937d7d9eb55c863'
    spec = importlib.util.spec_from_file_location('review_materializer', helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    manifest = json.loads(manifest_path.read_bytes())
    assert len(manifest['files']) == 319
    with tempfile.TemporaryDirectory(prefix='inputs-028-', dir=HERE) as temporary:
        root = Path(temporary) / 'restored'
        materialized = helper.materialize(manifest_path, root, archive_path)
        records = {r['path']: r for r in manifest['files']}
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        assert actual == set(records)
        for name, record in records.items():
            assert (root / name).stat().st_size == record['bytes']
            assert sha(root / name) == record['sha256']
        closure = []
        for check in manifest['runtime_dependency_checks']:
            path = root / check['manifest']
            assert sha(path) == check['sha256']
            lock = json.loads(path.read_bytes())
            if 'files' in lock:
                maps = [(path.parent.parent, lock['files'])]
            elif 'root_source_sha256' in lock:
                maps = [(root, lock['root_source_sha256']),
                        (path.parent, lock['package_sha256'])]
            else:
                maps = [(root, lock['source_hashes_by_deployed_relative_path']),
                        (path.parent, lock['package_file_sha256'])]
            count = 0
            for base, entries in maps:
                for name, expected in entries.items():
                    target = (base / name).resolve(strict=True)
                    assert target.is_relative_to(root)
                    assert target.relative_to(root).as_posix() in records
                    assert sha(target) == expected
                    count += 1
            assert count == check['references_verified']
            closure.append({'manifest': check['manifest'], 'references': count,
                            'sha256': sha(path), 'all_references_verified': True})
        assert sha(root / 'final-validation-v002/source-lock.json') == LOCK_SHA
        new = json.loads((root / 'candidate-vllm-final-width15-028.json').read_bytes())
        old_path = WORKSPACE / 'work/archive026-final/runs/candidate-vllm-width15-persistent-026/config.json'
        old = json.loads(old_path.read_bytes())
        assert new['command'] == old['command'] and new['env'] == old['env']
        assert new['max_runtime_seconds'] is None
        assert new['memory_limit_bytes'] == 70000000000
        sensitive = [name for name in records if 'secrets/' in name or name.endswith('api.key')]
        assert sensitive == []
        report = {'scope': 'CPU source verification only; no deployed code, tasks, CUDA or inference executed',
                  'manifest_sha256': MANIFEST_SHA, 'archive_sha256': ARCHIVE_SHA,
                  'materializer_sha256': sha(helper_path), 'materializer_result': materialized,
                  'all319_paths_sizes_hashes_materialized_and_verified': True,
                  'runtime_dependency_closure': closure,
                  'final_config_sha256': sha(root / 'candidate-vllm-final-width15-028.json'),
                  '026_archived_config_sha256': sha(old_path),
                  'command_and_env_exactly_equal_026': True,
                  'persistent_runtime_limit_null': True, 'memory_limit_bytes': 70000000000,
                  'guard_sha256': sha(root / 'serve_guarded.py'),
                  'model_manifest_sha256': sha(root / 'models.lock.json'),
                  'parser_plugin_sha256': sha(root / 'plugins/ripple-prefill-v003/ripple_prefill_reasoning.py'),
                  'secret_paths_present': sensitive,
                  'runtime_verdict': 'Pending independent stage evidence review; source closure is not runtime validation'}
        (HERE / '028-INPUTS-REVIEW.json').write_bytes((json.dumps(report, indent=2) + '\n').encode())
    print(json.dumps({'file_count': materialized['file_count'], 'source_locks': len(closure),
                      'all_pass': True, 'command_and_env_exactly_equal_026': True}))


if __name__ == '__main__':
    main()
