"""Additional CPU refusal tests against exact copied Docker-wrapper source."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'source'))
import entrypoint
import healthcheck


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='review-', dir=HERE)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / 'deployments').mkdir()
        self.current = self.root / 'deployments/current.json'
        self.current.write_text('{"run_id":"old-run"}')

    def patches(self, locker, launcher):
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.dict(sys.modules, {'fcntl': locker}))
        stack.enter_context(mock.patch.dict(entrypoint.os.environ, {'RIPPLE_PROFILE': 'standard'}))
        stack.enter_context(mock.patch.object(entrypoint, 'ROOT', self.root))
        stack.enter_context(mock.patch.object(entrypoint, 'load_launcher', return_value=launcher))
        stack.enter_context(mock.patch.object(entrypoint, 'Path', side_effect=lambda p:
            self.root / 'models' if p == '/workspace/models' else Path(p)))
        stack.enter_context(mock.patch.object(entrypoint.os, 'open', return_value=123))
        stack.enter_context(mock.patch.object(entrypoint.os, 'set_inheritable'))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        return stack

    def test_second_owner_cannot_clear_current_download_or_launch(self):
        locker = SimpleNamespace(LOCK_EX=1, LOCK_NB=2,
                                 flock=mock.Mock(side_effect=BlockingIOError))
        launcher = mock.Mock()
        before = self.current.read_bytes()
        with self.patches(locker, launcher), \
             mock.patch.object(entrypoint.subprocess, 'run') as download, \
             mock.patch.object(entrypoint.os, 'execv') as execute:
            with self.assertRaises(BlockingIOError):
                entrypoint.main()
        self.assertEqual(self.current.read_bytes(), before)
        download.assert_not_called()
        launcher.main.assert_not_called()
        execute.assert_not_called()

    def test_stale_health_pointer_cleared_before_download_but_history_retained(self):
        locker = SimpleNamespace(LOCK_EX=1, LOCK_NB=2, flock=mock.Mock())
        launcher = mock.Mock()
        previous = self.root / 'deployments/old-run'
        previous.mkdir()
        (previous / 'config.json').write_bytes(b'original-config')

        def interrupted_download(*args, **kwargs):
            self.assertFalse(self.current.exists())
            raise InterruptedError('fixture interrupted restore')

        with self.patches(locker, launcher), \
             mock.patch.object(entrypoint.subprocess, 'run', side_effect=interrupted_download), \
             mock.patch.object(entrypoint.os, 'execv') as execute:
            with self.assertRaises(InterruptedError):
                entrypoint.main()
        self.assertFalse(self.current.exists())
        self.assertEqual((previous / 'config.json').read_bytes(), b'original-config')
        launcher.main.assert_not_called()
        execute.assert_not_called()

    def test_pin_failure_precedes_lock_state_changes_and_download(self):
        locker = SimpleNamespace(LOCK_EX=1, LOCK_NB=2, flock=mock.Mock())
        launcher = mock.Mock()
        launcher.verify_package.side_effect = ValueError('fixture changed source')
        before = self.current.read_bytes()
        with self.patches(locker, launcher), \
             mock.patch.object(entrypoint.subprocess, 'run') as download, \
             mock.patch.object(entrypoint.os, 'execv') as execute:
            with self.assertRaises(ValueError):
                entrypoint.main()
        locker.flock.assert_not_called()
        self.assertEqual(self.current.read_bytes(), before)
        download.assert_not_called()
        execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
