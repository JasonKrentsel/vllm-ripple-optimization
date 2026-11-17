"""CPU-only launcher behavior tests. GPU/OS process operations are mocked."""
import contextlib
import copy
import io
import json
import math
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import launch

HERE = Path(__file__).resolve().parent


def inventory(total=72_000_000_000):
    return {'nvml_device_count': 1, 'nvml_total_bytes': total,
            'nvml_free_bytes': total - 256_000_000, 'nvml_used_bytes': 256_000_000,
            'compute_pids': [], 'gpu_uuid': 'GPU-fixture'}


def probe(total=72_000_000_000):
    return {'before_cuda': inventory(total), 'cuda_device_count': 1,
            'cuda_total_bytes': total, 'cuda_free_bytes': total - 512_000_000,
            'sm': [12, 0], 'torch_version': '2.14.0+cu132', 'torch_cuda': '13.2'}


class PortableLauncherTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='cpu-launch-', dir=HERE)
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.template = json.loads((HERE / 'template-028.json').read_bytes())

    def derive(self, gpu=None, idle=None, profile='standard'):
        gpu = gpu or probe()
        idle = idle or {'before_cuda': copy.deepcopy(gpu['before_cuda'])}
        return launch.derive_config(self.template, profile, 'test-run', gpu, idle)

    def test_exact_byte_budget_across_actual_cuda_denominators(self):
        for total in (72_000_000_000, 72 * 1024**3, 101_975_851_008):
            with self.subTest(total=total):
                cfg, sizing = self.derive(probe(total))
                command = cfg['command']
                value = command[command.index('--gpu-memory-utilization') + 1]
                self.assertEqual(math.ceil(total * float(value)), 66_794_182_411)
                self.assertEqual(sizing['pinned_formula_requested_bytes'], launch.BUDGET)
                self.assertNotIn('--kv-cache-memory-bytes', command)
                self.assertNotIn('--num-gpu-blocks-override', command)
                self.assertEqual(cfg['memory_limit_bytes'], 70_000_000_000)
                self.assertIsNone(cfg['max_runtime_seconds'])
                self.assertEqual(cfg['startup_timeout_seconds'], 3600)
                self.assertEqual(cfg['env'], self.template['env'])

    def test_fair_profile_changes_only_two_serving_flags(self):
        standard, _ = self.derive()
        fair, _ = self.derive(profile='fair')
        expected = standard['command'].copy()
        expected[expected.index('--max-num-batched-tokens') + 1] = '2048'
        expected.extend(['--long-prefill-token-threshold', '1024'])
        self.assertEqual(fair['command'], expected)
        self.assertEqual(standard['env'], fair['env'])
        self.assertEqual(self.template, json.loads((HERE / 'template-028.json').read_bytes()))

    def test_insufficient_memory_wrong_gpu_and_nonidle_refuse(self):
        mutations = [
            lambda p, i: p.update(cuda_free_bytes=launch.BUDGET - 1),
            lambda p, i: p.update(cuda_total_bytes=launch.BUDGET - 1),
            lambda p, i: p.update(cuda_free_bytes=True),
            lambda p, i: p.update(sm=[10, 0]),
            lambda p, i: p.update(cuda_device_count=2),
            lambda p, i: p.update(torch_cuda='13.0'),
            lambda p, i: p['before_cuda'].update(compute_pids=[123]),
            lambda p, i: i['before_cuda'].update(compute_pids=[321]),
            lambda p, i: i['before_cuda'].update(gpu_uuid='GPU-other'),
            lambda p, i: i['before_cuda'].update(nvml_total_bytes=launch.CEILING),
            lambda p, i: i['before_cuda'].update(nvml_free_bytes=launch.BUDGET - 1),
            lambda p, i: i['before_cuda'].update(nvml_used_bytes=1024**3 + 1),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                gpu = probe()
                idle = {'before_cuda': inventory()}
                mutate(gpu, idle)
                with self.assertRaises(ValueError):
                    self.derive(gpu, idle)

    def test_fresh_paths_and_write_new_never_replace_evidence(self):
        for relative in ('deployments/test-run', 'test-run.json', 'runs/test-run'):
            with self.subTest(relative=relative):
                parent = self.root / relative.replace('/', '-')
                parent.mkdir()
                target = parent / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('existing evidence')
                with self.assertRaises(FileExistsError):
                    launch.fresh_paths(parent, 'test-run')
                self.assertEqual(target.read_text(), 'existing evidence')
        target = self.root / 'already.json'
        target.write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            launch.write_new(target, {'new': True})
        self.assertEqual(target.read_bytes(), b'original')
        for value in ('../escape', 'UPPER', '/absolute', 'with space'):
            with self.assertRaises(ValueError):
                launch.fresh_paths(self.root, value)

    def test_runtime_byte_tamper_refuses_before_any_launch(self):
        package = self.root / 'package'
        runtime = self.root / 'runtime'
        package.mkdir()
        runtime.mkdir()
        rows = []
        for index in range(319):
            name = 'models.lock.json' if index == 0 else f'fixture-{index}.txt'
            content = (json.dumps([{'files': list(range(19))}]).encode()
                       if index == 0 else b'pinned CPU fixture\r\n')
            path = runtime / name
            path.write_bytes(content)
            rows.append({'path': name, 'bytes': len(content), 'sha256': launch.sha(path)})
        (package / 'final028-inputs-manifest.json').write_text(json.dumps({'files': rows}))
        with mock.patch.object(launch, 'HERE', package):
            self.assertEqual(len(launch.verify_runtime(runtime)['files']), 319)
            (runtime / 'fixture-18.txt').write_bytes(b'altered CPU fixture!\r\n')
            with self.assertRaisesRegex(ValueError, 'runtime bytes differ'):
                launch.verify_runtime(runtime)

    def exercise_main(self, prepare_only=False, bad_gpu=False):
        events = []
        python = self.root / 'venvs/vllm-offline-check-001/bin/python'
        pins = launch.verify_package()
        process = mock.Mock(pid=12345)
        process.poll.return_value = None

        def checked(command, log, env, *, capture=False):
            args = list(map(str, command))
            name = args[-1] if 'gpu_probe.py' in ' '.join(args) else Path(args[0]).name
            events.append(('child_completed', name))
            self.assertEqual(args[0], str(python)) if 'gpu_probe.py' in ' '.join(args) else None
            self.assertEqual(env['PYTHONNOUSERSITE'], '1')
            if name == 'cuda':
                gpu = probe()
                if bad_gpu:
                    gpu['cuda_free_bytes'] = launch.BUDGET - 1
                return json.dumps(gpu)
            if name == 'nvml':
                return json.dumps({'before_cuda': inventory()})
            return 'release 13.2'

        def popen(command, **kwargs):
            events.append(('guard_spawn', list(command)))
            self.assertTrue(kwargs['start_new_session'])
            self.assertEqual(command[:2], [str(python), str(self.root / 'serve_guarded.py')])
            self.assertNotIn('VLLM_API_KEY', kwargs['env'])
            return process

        def ready(root, run_id, actual):
            self.assertIs(actual, process)
            events.append(('ready', run_id))
            return {'ready_after_seconds': 1}

        sock = mock.MagicMock()
        sock.__enter__.return_value.connect_ex.return_value = 111
        with contextlib.ExitStack() as stack:
            for name, replacement in [('ROOT', self.root), ('PYTHON', python)]:
                stack.enter_context(mock.patch.object(launch, name, replacement))
            stack.enter_context(mock.patch.object(launch, 'verify_package', return_value=pins))
            stack.enter_context(mock.patch.object(launch, 'verify_runtime', return_value={}))
            stack.enter_context(mock.patch.object(launch.platform, 'system', return_value='Linux'))
            stack.enter_context(mock.patch.object(launch.platform, 'machine', return_value='x86_64'))
            stack.enter_context(mock.patch.object(launch.shutil, 'which', return_value='uv'))
            stack.enter_context(mock.patch.object(launch.subprocess, 'check_output', return_value='uv 0.13.4'))
            stack.enter_context(mock.patch.object(launch.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout='fixture-commit\n')))
            stack.enter_context(mock.patch.object(launch.socket, 'socket', return_value=sock))
            stack.enter_context(mock.patch.object(launch, 'checked', side_effect=checked))
            spawn = stack.enter_context(mock.patch.object(launch.subprocess, 'Popen', side_effect=popen))
            stack.enter_context(mock.patch.object(launch, 'wait_ready', side_effect=ready))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            argv = ['--run-id', 'test-main'] + (['--prepare-only'] if prepare_only else [])
            if bad_gpu:
                with self.assertRaises(ValueError):
                    launch.main(argv)
                spawn.assert_not_called()
                self.assertFalse((self.root / 'test-main.json').exists())
            else:
                self.assertEqual(launch.main(argv), 0)
                self.assertEqual(spawn.call_count, 0 if prepare_only else 1)
        return events

    def test_main_waits_for_cuda_child_then_nvml_child_before_guard(self):
        events = self.exercise_main()
        cuda = events.index(('child_completed', 'cuda'))
        nvml = events.index(('child_completed', 'nvml'))
        guard = next(i for i, e in enumerate(events) if e[0] == 'guard_spawn')
        self.assertLess(cuda, nvml)
        self.assertLess(nvml, guard)
        receipt = json.loads((self.root / 'deployments/test-main/deployment.json').read_bytes())
        self.assertTrue(receipt['guard_has_no_cuda_import'])
        self.assertEqual(receipt['gpu_probe']['cuda_total_bytes'], 72_000_000_000)
        self.assertEqual(receipt['sizing']['pinned_formula_requested_bytes'], launch.BUDGET)

    def test_prepare_only_never_spawns_server(self):
        events = self.exercise_main(prepare_only=True)
        self.assertFalse(any(e[0] == 'guard_spawn' for e in events))
        self.assertTrue((self.root / 'test-main.json').exists())
        self.assertFalse((self.root / 'deployments/test-main/launch-receipt.json').exists())

    def test_invalid_probe_aborts_before_config_or_launch(self):
        self.exercise_main(bad_gpu=True)

    def ready_fixture(self):
        directory = self.root / 'runs/test-ready'
        directory.mkdir(parents=True)
        state = {'run_id': 'test-ready', 'supervisor_pid': 1234, 'phase': 'ready',
                 'sampled_peak_gpu_memory_bytes': 68_000_000_000}
        launch.write_new(directory / 'state.json', state)
        (self.root / 'secrets').mkdir()
        (self.root / 'secrets/api.key').write_text('fixture-secret')
        process = mock.Mock(pid=1234)
        process.poll.return_value = None
        return state, process

    def test_ready_requires_live_guard_and_authenticated_ripple(self):
        state, process = self.ready_fixture()
        response = mock.MagicMock()
        response.__enter__.return_value.status = 200
        response.__enter__.return_value.read.return_value = b'{"data":[{"id":"ripple"}]}'
        with mock.patch.object(launch.urllib.request, 'urlopen', return_value=response) as call:
            self.assertEqual(launch.wait_ready(self.root, 'test-ready', process, timeout=2), state)
            request = call.call_args.args[0]
            self.assertEqual(request.full_url, 'http://127.0.0.1:8000/v1/models')
            self.assertEqual(request.get_header('Authorization'), 'Bearer fixture-secret')
        process.poll.return_value = 0
        with self.assertRaisesRegex(RuntimeError, 'exited'):
            launch.wait_ready(self.root, 'test-ready', process, timeout=2)

    def test_ready_refuses_exact_ceiling_wrong_pid_and_unhealthy_model(self):
        state, process = self.ready_fixture()
        path = self.root / 'runs/test-ready/state.json'
        for key, value in [('sampled_peak_gpu_memory_bytes', launch.CEILING),
                           ('supervisor_pid', 1111)]:
            changed = dict(state, **{key: value})
            path.write_text(json.dumps(changed))
            with self.assertRaises(RuntimeError):
                launch.wait_ready(self.root, 'test-ready', process, timeout=2)
        path.write_text(json.dumps(state))
        response = mock.MagicMock()
        response.__enter__.return_value.status = 200
        response.__enter__.return_value.read.return_value = b'{"data":[{"id":"other"}]}'
        with mock.patch.object(launch.urllib.request, 'urlopen', return_value=response), \
                mock.patch.object(launch.time, 'monotonic', side_effect=[0, 0, 3]), \
                mock.patch.object(launch.time, 'sleep'):
            with self.assertRaises(TimeoutError):
                launch.wait_ready(self.root, 'test-ready', process, timeout=2)


if __name__ == '__main__':
    unittest.main()
