"""CPU-only refusal and evidence-retention tests; no network/GPU subprocesses."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import run_agentic as controller


SOURCE = Path(controller.__file__).resolve().parent
REPO = SOURCE.parent


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run_id = 'final-test-001'
        self.run = self.root / 'runs' / self.run_id
        self.run.mkdir(parents=True)
        self.package = self.root / 'final-validation-v002'
        self.package.mkdir()
        shutil.copyfile(SOURCE / 'run_agentic.py', self.package / 'run_agentic.py')
        shutil.copytree(REPO / 'bench-v3-r4-isinstance', self.root / 'bench-v3-r4-isinstance', ignore=shutil.ignore_patterns('__pycache__'))
        (self.root / 'matrix-plan-003').mkdir()
        shutil.copyfile(REPO / 'research/pod-b-width15-complete-analysis-v001/bound-agentic-tasks-headroom.json', self.root / 'matrix-plan-003/agentic-tasks-headroom.json')
        files = {p.relative_to(self.root).as_posix(): controller.sha(p) for p in (self.root / 'bench-v3-r4-isinstance').iterdir() if p.is_file()}
        files['matrix-plan-003/agentic-tasks-headroom.json'] = controller.TASK_SHA
        for name in ('reset_owned_prefix.py', 'snapshot_evidence.py', 'run_authenticated.py'):
            shutil.copyfile(REPO / 'scripts' / name, self.root / name)
            files[name] = controller.sha(self.root / name)
        cache = self.root / 'cache-control-v002/run_cold_stage.py'
        cache.parent.mkdir()
        cache.write_text('# Mock fixture source; execution injected, no HTTP\n')
        files['cache-control-v002/run_cold_stage.py'] = controller.sha(cache)
        controller.save(self.package / 'source-lock.json', {'files': files})
        self.cfg = {'run_id': self.run_id, 'base_url': 'http://127.0.0.1:8000'}
        controller.save(self.run / 'config.json', self.cfg)
        controller.save(self.root / (self.run_id + '.json'), self.cfg)
        (self.root / 'serve_guarded.py').write_text('# Mock guard; never executed\n')
        self.state = {'run_id': self.run_id, 'phase': 'ready', 'sampled_peak_gpu_memory_bytes': 69_000_000_000,
                      'memory_limit_bytes': controller.LIMIT, 'supervisor_pid': 100, 'server_pid': 101}
        controller.save(self.run / 'state.json', self.state)
        for name in ('final-validation-v002/run_agentic.py', 'final-validation-v002/source-lock.json', self.run_id + '.json', 'serve_guarded.py'):
            files[name] = controller.sha(self.root / name)
        self.manifest = self.run / 'inputs-manifest.final001.json'
        controller.save(self.manifest, {'files': [{'path': path, 'sha256': digest} for path, digest in files.items()]})
        self.python = self.root / 'venvs/selected/bin/python'
        self.python.parent.mkdir(parents=True)
        self.python.write_text('Mock entry point; never executed')
        self.args = argparse.Namespace(run_id=self.run_id, concurrency=2, server_manifest=self.manifest,
                                       server_manifest_sha256=controller.sha(self.manifest), expected_gpu_uuid='GPU-1234-abcd',
                                       python=self.python, prior_c2_controller=None, max_runtime_seconds=1800)
        self.calls = []
        self.bench_rc = 0
        self.snapshot_rc = 0
        self.snapshot_timeout = False
        self.reset_pass = True
        self.malformed_summary = False
        self.patch_here = patch.object(controller, 'HERE', self.package)
        self.patch_file = patch.object(controller, '__file__', str(self.package / 'run_agentic.py'))
        self.patch_here.start(); self.patch_file.start()
        self.addCleanup(self.patch_here.stop); self.addCleanup(self.patch_file.stop)

    def runner(self, argv, log, timeout):
        self.calls.append(argv)
        Path(log).write_text('Mock subprocess log\n')
        if any(str(x).endswith('reset_owned_prefix.py') for x in argv):
            label = argv[argv.index('--label') + 1]
            out = self.run / ('prefix-reset-' + label); out.mkdir()
            controller.save(out / 'summary.json', {'pass': self.reset_pass, 'reset_confirmed': self.reset_pass,
                'run_id': self.run_id, 'label': label, 'driver_sha256': controller.sha(self.root / 'reset_owned_prefix.py'),
                'helper_sha256': controller.sha(self.root / 'cache-control-v002/run_cold_stage.py')})
            return {'returncode': 0, 'timed_out': False}
        if any(str(x).endswith('ripple_bench.py') for x in argv):
            out = Path(argv[argv.index('--output') + 1]); out.mkdir()
            if self.malformed_summary:
                (out / 'summary.json').write_text('null')
            else:
                controller.save(out / 'summary.json', {'pass': self.bench_rc == 0, 'task_count': 12,
                    'success_count': 12 if self.bench_rc == 0 else 10, 'sampled_memory_limit_pass': True})
            return {'returncode': self.bench_rc, 'timed_out': False}
        label = argv[argv.index('--label') + 1]
        out = self.run / ('evidence-' + label); out.mkdir()
        (out / 'metrics.txt').write_text('complete mocked metrics\n')
        return {'returncode': self.snapshot_rc, 'timed_out': self.snapshot_timeout}

    def execute(self, owner=None):
        return controller.execute(self.args, root=self.root, runner=self.runner,
                                  query_gpu=lambda: 'GPU-1234-abcd', now=lambda: 10_000,
                                  validate_owner=owner or (lambda root, run_id, state: None))

    def test_success_command_caps_and_venv_entrypoint(self):
        report = self.execute()
        self.assertTrue(report['controller_pass'])
        command = report['steps'][1]['argv']
        self.assertEqual(command[0], str(self.python))
        self.assertEqual(command[2], str(self.python))
        self.assertEqual(command[command.index('--split') + 1], 'heldout')
        self.assertEqual(command[command.index('--max-tokens') + 1], '8192')
        self.assertEqual(command[command.index('--max-turns') + 1], '8')
        self.assertEqual(report['deadline_unix'], 11800)

    def test_changed_worker_refused_before_reset(self):
        with (self.root / 'bench-v3-r4-isinstance/tool_worker.py').open('a') as file:
            file.write('\n')
        with self.assertRaises(RuntimeError): self.execute()
        self.assertEqual(self.calls, [])

    def test_changed_task_manifest_or_config_refused(self):
        for relative in ('matrix-plan-003/agentic-tasks-headroom.json', 'runs/' + self.run_id + '/config.json', 'runs/' + self.run_id + '/inputs-manifest.final001.json'):
            path = self.root / relative; original = path.read_bytes()
            path.write_bytes(b'{}')
            with self.assertRaises(RuntimeError): self.execute()
            path.write_bytes(original)
        self.assertEqual(self.calls, [])

    def test_wrong_gpu_memory_or_owner_refused(self):
        self.args.expected_gpu_uuid = 'GPU-dead-beef'
        with self.assertRaises(RuntimeError): self.execute()
        self.args.expected_gpu_uuid = 'GPU-1234-abcd'
        self.state['sampled_peak_gpu_memory_bytes'] = controller.LIMIT
        controller.save(self.run / 'state.json', self.state)
        with self.assertRaises(RuntimeError): self.execute()
        self.state['sampled_peak_gpu_memory_bytes'] -= 1
        controller.save(self.run / 'state.json', self.state)
        with self.assertRaises(RuntimeError): self.execute(owner=lambda *args: (_ for _ in ()).throw(RuntimeError('wrong owned PID')))
        self.assertEqual(self.calls, [])

    def test_failed_suite_always_snapshots_and_preserves_returncode(self):
        self.bench_rc = 1
        report = self.execute()
        self.assertFalse(report['controller_pass'])
        self.assertEqual(report['benchmark_returncode'], 1)
        self.assertEqual(report['raw_benchmark_summary']['success_count'], 10)
        self.assertEqual([r['name'] for r in report['steps']], ['reset', 'benchmark', 'snapshot'])
        self.assertTrue(any('metrics.txt' in path for path in report['artifact_sha256']))

    def test_reset_failure_skips_inference_but_snapshots(self):
        self.reset_pass = False
        report = self.execute()
        self.assertFalse(report['benchmark_started'])
        self.assertEqual([r['name'] for r in report['steps']], ['reset', 'snapshot'])

    def test_snapshot_failure_falls_back_and_malformed_summary_is_controlled(self):
        self.snapshot_rc = 1; self.malformed_summary = True
        report = self.execute()
        self.assertFalse(report['controller_pass'])
        self.assertIn('summary_error', report)
        self.assertTrue(any('fallback-snapshot/state.json' in path for path in report['artifact_sha256']))

    def test_c1_requires_finished_bound_c2(self):
        self.args.concurrency = 1
        with self.assertRaises(RuntimeError): self.execute()
        self.args.concurrency = 2
        self.execute()
        self.args.concurrency = 1
        self.args.prior_c2_controller = self.run / 'final-agentic-controller-c2-001/summary.json'
        self.assertTrue(self.execute()['controller_pass'])

    def test_snapshot_timeout_with_zero_exit_still_fails(self):
        self.snapshot_timeout = True
        report = self.execute()
        self.assertFalse(report['controller_pass'])
        self.assertTrue(any('fallback-snapshot/state.json' in path for path in report['artifact_sha256']))

    def test_process_timeout_terminates_only_created_process_group(self):
        class Child:
            pid = 34567
            returncode = -15
            def __init__(self): self.calls = 0
            def wait(self, timeout):
                self.calls += 1
                if self.calls == 1: raise subprocess.TimeoutExpired('mock child', timeout)
                return self.returncode
        child = Child()
        log = self.root / 'timeout-test.log'
        with patch.object(controller.os, 'name', 'posix'), patch.object(controller.subprocess, 'Popen', return_value=child) as popen, patch.object(controller.os, 'killpg', create=True) as kill:
            result = controller.run_process(['mock'], log, 5)
        self.assertTrue(result['timed_out'])
        self.assertTrue(popen.call_args.kwargs['start_new_session'])
        kill.assert_called_once_with(34567, controller.signal.SIGTERM)


if __name__ == '__main__':
    unittest.main()
