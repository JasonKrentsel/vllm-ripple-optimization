"""CPU tests for persistent state, foreground launch and authenticated readiness.

Linux flock, exec and process operations are mocked on Windows. These tests
exercise the wrapper, not Docker Engine, downloaded dependencies or a real GPU.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import entrypoint
import healthcheck

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


class ContainerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='cpu-container-', dir=HERE)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_foreground_guard_after_exact_preflight_and_download(self):
        events = []
        locker = SimpleNamespace(LOCK_EX=1, LOCK_NB=2, flock=lambda *a: events.append('lock'))
        launcher = mock.Mock()
        launcher.verify_package.side_effect = lambda: events.append('pins')
        launcher.verify_runtime.side_effect = lambda root: events.append('runtime')

        def prepare(args):
            events.append('prepare')
            self.assertEqual(args[:2], ['--profile', 'fair'])
            self.assertEqual(args[-1], '--prepare-only')
            run_id = args[3]
            directory = self.root / 'deployments' / run_id
            directory.mkdir()
            (self.root / (run_id + '.json')).write_text('{"memory_limit_bytes":70000000000}')

        launcher.main.side_effect = prepare

        def foreground(python, argv):
            events.append('exec')
            current = json.loads((self.root / 'deployments/current.json').read_text())['run_id']
            self.assertEqual(argv, [str(entrypoint.PYTHON), str(self.root / 'serve_guarded.py'),
                                    str(self.root / (current + '.json'))])
            self.assertEqual((self.root / 'deployments' / current / 'config.json').read_bytes(),
                             (self.root / (current + '.json')).read_bytes())

        with mock.patch.dict(sys.modules, {'fcntl': locker}), \
             mock.patch.dict(entrypoint.os.environ, {'RIPPLE_PROFILE': 'fair'}), \
             mock.patch.object(entrypoint, 'ROOT', self.root), \
             mock.patch.object(entrypoint, 'load_launcher', return_value=launcher), \
             mock.patch.object(entrypoint.os, 'open', return_value=123), \
             mock.patch.object(entrypoint.os, 'set_inheritable') as inherit, \
             mock.patch.object(entrypoint.subprocess, 'run', side_effect=lambda *a, **k: events.append('models')) as download, \
             mock.patch.object(entrypoint.os, 'execv', side_effect=foreground), \
             mock.patch.object(entrypoint, 'Path', side_effect=lambda p: self.root / 'models' if p == '/workspace/models' else Path(p)), \
             contextlib.redirect_stdout(io.StringIO()):
            entrypoint.main()
        self.assertEqual(events, ['pins', 'runtime', 'lock', 'models', 'prepare', 'exec'])
        inherit.assert_called_once_with(123, True)
        self.assertTrue(download.call_args.kwargs['check'])

    def test_download_failure_never_starts_guard(self):
        locker = SimpleNamespace(LOCK_EX=1, LOCK_NB=2, flock=mock.Mock())
        launcher = mock.Mock()
        with mock.patch.dict(sys.modules, {'fcntl': locker}), \
             mock.patch.object(entrypoint, 'ROOT', self.root), \
             mock.patch.object(entrypoint, 'load_launcher', return_value=launcher), \
             mock.patch.object(entrypoint.os, 'open', return_value=123), \
             mock.patch.object(entrypoint.os, 'set_inheritable'), \
             mock.patch.object(entrypoint.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, ['restore'])), \
             mock.patch.object(entrypoint.os, 'execv') as execute, \
             mock.patch.object(entrypoint, 'Path', side_effect=lambda p: self.root / 'models' if p == '/workspace/models' else Path(p)), \
             contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(subprocess.CalledProcessError):
                entrypoint.main()
        launcher.main.assert_not_called()
        execute.assert_not_called()

    def test_bad_profile_refused_before_restore(self):
        with mock.patch.dict(sys.modules, {'fcntl': SimpleNamespace()}), \
             mock.patch.dict(entrypoint.os.environ, {'RIPPLE_PROFILE': 'bad'}), \
             mock.patch.object(entrypoint, 'load_launcher') as load:
            with self.assertRaises(ValueError):
                entrypoint.main()
        load.assert_not_called()

    def test_restarts_preserve_earlier_configs(self):
        for run_id in ('first', 'second'):
            (self.root / 'deployments' / run_id).mkdir(parents=True)
            (self.root / (run_id + '.json')).write_text(run_id)
            entrypoint.publish_current(self.root, run_id)
        self.assertEqual((self.root / 'deployments/first/config.json').read_text(), 'first')
        self.assertEqual(json.loads((self.root / 'deployments/current.json').read_text()), {'run_id': 'second'})

    def fixture_health(self, phase='ready', peak=68_613_373_952):
        (self.root / 'deployments').mkdir(exist_ok=True)
        (self.root / 'runs/test').mkdir(parents=True, exist_ok=True)
        (self.root / 'secrets').mkdir(exist_ok=True)
        (self.root / 'deployments/current.json').write_text('{"run_id":"test"}')
        (self.root / 'secrets/api.key').write_text('test-secret')
        (self.root / 'runs/test/state.json').write_text(json.dumps({
            'run_id': 'test', 'phase': phase, 'sampled_peak_gpu_memory_bytes': peak,
            'supervisor_pid': 10, 'server_pid': 11}))

    def test_health_requires_ready_under_budget_live_pids_and_auth(self):
        self.fixture_health()
        response = io.BytesIO(b'{"data":[{"id":"ripple"}]}')
        with mock.patch.object(healthcheck.os, 'kill') as alive, \
             mock.patch.object(healthcheck.urllib.request, 'urlopen', return_value=response) as get:
            healthcheck.check(self.root)
        self.assertEqual(alive.call_args_list, [mock.call(10, 0), mock.call(11, 0)])
        request = get.call_args.args[0]
        self.assertEqual(request.get_header('Authorization'), 'Bearer test-secret')
        self.assertEqual(request.full_url, 'http://127.0.0.1:8000/v1/models')
        for phase, peak in [('starting', 1), ('ready', 70_000_000_000)]:
            self.fixture_health(phase, peak)
            with self.assertRaises(RuntimeError), mock.patch.object(healthcheck.urllib.request, 'urlopen') as get:
                healthcheck.check(self.root)
            get.assert_not_called()

    def test_dead_guard_is_unhealthy_even_if_http_responds(self):
        self.fixture_health()
        with mock.patch.object(healthcheck.os, 'kill', side_effect=ProcessLookupError), \
             mock.patch.object(healthcheck.urllib.request, 'urlopen') as get:
            with self.assertRaises(ProcessLookupError):
                healthcheck.check(self.root)
        get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
