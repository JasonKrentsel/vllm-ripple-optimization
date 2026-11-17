import argparse
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch

import cold_launch as module


class SafetyTests(unittest.TestCase):
    def setUp(self):
        owned = Path(__file__).resolve().parent / 'test-temp'
        owned.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=owned)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_existing_root_and_workspace_escape_are_refused(self):
        cache = self.root / 'cache'
        run = self.root / 'runs' / 'test'
        module.validate_roots(cache, run, self.root)
        cache.mkdir()
        with self.assertRaisesRegex(RuntimeError, 'existing'):
            module.validate_roots(cache, run, self.root)
        with self.assertRaisesRegex(RuntimeError, 'escapes'):
            module.validate_roots(self.root.parent / 'unowned-cache', run, self.root)

    def test_inherited_remote_and_compiler_overrides_fail(self):
        for env in ({'TRITON_REMOTE_CACHE_BACKEND': 'arbitrary.Class'}, {'FLASHINFER_NO_DOWNLOAD': '1', 'CXX': '/unexpected/compiler'}):
            with self.subTest(env=env), self.assertRaises(RuntimeError):
                module.validate_environment(env, {})
        module.validate_environment({'PATH': '/irrelevant'}, {})

    def test_serving_parameter_mutation_is_refused(self):
        pins = json.loads((module.HERE / 'pins.json').read_text())
        config = json.loads((module.HERE / 'cold-vllm-baseline-014.json').read_text())
        baseline = copy.deepcopy(config)
        baseline.pop('env')
        baseline['command'][0] = '/old/bin/vllm'
        module.validate_config(config, baseline, pins)
        config['command'][config['command'].index('--max-model-len') + 1] = '65536'
        with self.assertRaisesRegex(RuntimeError, 'parameters differ'):
            module.validate_config(config, baseline, pins)

    def test_toolchain_version_mismatch_fails(self):
        original = {'tools': [{'argv': ['nvcc', '--version'], 'returncode': 0, 'output': 'expected'}]}
        with patch('cold_launch.shutil.which', return_value='/fake/nvcc'), \
             patch('cold_launch.subprocess.run', return_value=subprocess.CompletedProcess([], 0, 'wrong', '')):
            with self.assertRaisesRegex(RuntimeError, 'Toolchain metadata differs'):
                module.inspect_tools(original, {'PATH': '/fake'}, self.root)

    def test_detached_launch_owns_unchanged_guard_and_never_uses_shell(self):
        pins = json.loads((module.HERE / 'pins.json').read_text())
        config = json.loads((module.HERE / 'cold-vllm-baseline-014.json').read_text())
        guard = self.root / 'guard.py'
        guard.write_text('# unchanged guard fixture\n')
        other = self.root / 'input.json'
        other.write_text('{}')
        pins.update(cold_root=str(self.root / 'cold'), runtime_root=str(self.root / 'run'), guard_sha256=module.sha(guard))
        args = argparse.Namespace(guard=guard, baseline=other, provenance=other, environment_report=other)
        with patch('cold_launch.validate_roots'), \
             patch('cold_launch.subprocess.Popen', return_value=types.SimpleNamespace(pid=43210)) as spawn:
            receipt = module.launch(args, pins, config, {'passed': True}, {'PATH': '/pinned'})
        self.assertEqual(receipt['guard_pid'], 43210)
        argv = spawn.call_args.args[0]
        self.assertEqual(Path(argv[1]).read_bytes(), guard.read_bytes())
        self.assertTrue(spawn.call_args.kwargs['start_new_session'])
        self.assertNotIn('shell', spawn.call_args.kwargs)
        self.assertEqual(receipt['phase'], 'detached_guard_spawned_not_readiness')


if __name__ == '__main__':
    unittest.main()
