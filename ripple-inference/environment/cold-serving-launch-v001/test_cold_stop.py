import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cold_stop as module


class OwnedStopTests(unittest.TestCase):
    def setUp(self):
        parent = Path(__file__).resolve().parent / 'test-temp'
        parent.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name).resolve()
        self.cold = root / 'cold'
        inputs = self.cold / 'inputs'
        inputs.mkdir(parents=True)
        run = root / 'run'
        run.mkdir()
        (inputs / 'serve_guarded.py').write_text('# exact copied guard\n')
        (inputs / 'config.json').write_text(json.dumps({'run_id': 'owned-test'}))
        self.pins = {'cold_root': str(self.cold), 'runtime_root': str(run), 'venv': '/restored/venv', 'run_id': 'owned-test',
                     'guard_sha256': module.sha(inputs / 'serve_guarded.py'), 'config_sha256': module.sha(inputs / 'config.json')}
        self.argv = ['/restored/venv/bin/python', str(inputs / 'serve_guarded.py'), str(inputs / 'config.json')]
        receipt = {'guard_pid': 48201, 'guard_session_leader_pid': 48201, 'run_id': 'owned-test',
                   'cold_root': str(self.cold), 'argv': self.argv, 'run_state': str(run / 'state.json')}
        preflight = {**self.pins, 'passed': True}
        (self.cold / 'launch-receipt.json').write_text(json.dumps(receipt))
        (self.cold / 'preflight.json').write_text(json.dumps(preflight))
        (run / 'state.json').write_text(json.dumps({'run_id': 'owned-test', 'supervisor_pid': 48201}))
        self.process = {'argv': self.argv, 'start_ticks': 12345, 'state': 'S'}

    def test_valid_owned_guard_gets_only_pidfd_sigterm_then_wait(self):
        with patch('cold_stop.read_process', return_value=self.process), \
             patch('cold_stop.open_pidfd', return_value=99) as opened, \
             patch('cold_stop.send_term') as sent, \
             patch('cold_stop.wait_pidfd', return_value=True) as waited, \
             patch('cold_stop.os.close') as closed:
            result = module.stop_owned(self.cold, self.pins, 45)
        self.assertEqual(result['status'], 'guard_exited')
        opened.assert_called_once_with(48201)
        sent.assert_called_once_with(99)
        waited.assert_called_once_with(99, 45)
        closed.assert_called_once_with(99)

    def test_reused_pid_with_different_command_is_never_signaled(self):
        wrong = {**self.process, 'argv': ['/unrelated/service']}
        with patch('cold_stop.read_process', return_value=wrong), patch('cold_stop.send_term') as sent:
            with self.assertRaisesRegex(RuntimeError, 'cmdline differs'):
                module.stop_owned(self.cold, self.pins, 1)
        sent.assert_not_called()

    def test_pid_reuse_during_pidfd_open_is_refused(self):
        changed = {**self.process, 'start_ticks': 99999}
        with patch('cold_stop.read_process', side_effect=[self.process, changed]), \
             patch('cold_stop.open_pidfd', return_value=99), patch('cold_stop.os.close'), \
             patch('cold_stop.send_term') as sent:
            with self.assertRaisesRegex(RuntimeError, 'PID identity changed'):
                module.stop_owned(self.cold, self.pins, 1)
        sent.assert_not_called()

    def test_state_supervisor_mismatch_is_refused(self):
        state = Path(self.pins['runtime_root']) / 'state.json'
        state.write_text(json.dumps({'run_id': 'owned-test', 'supervisor_pid': 99999}))
        with patch('cold_stop.read_process', return_value=self.process), patch('cold_stop.send_term') as sent:
            with self.assertRaisesRegex(RuntimeError, 'supervisor PID/run id differs'):
                module.stop_owned(self.cold, self.pins, 1)
        sent.assert_not_called()

    def test_modified_frozen_config_is_refused(self):
        (self.cold / 'inputs/config.json').write_text('{"run_id":"changed"}')
        with patch('cold_stop.send_term') as sent:
            with self.assertRaisesRegex(RuntimeError, 'input hash differs'):
                module.stop_owned(self.cold, self.pins, 1)
        sent.assert_not_called()

    def test_already_exited_is_success_without_signal(self):
        with patch('cold_stop.read_process', side_effect=FileNotFoundError), patch('cold_stop.send_term') as sent:
            result = module.stop_owned(self.cold, self.pins, 1)
        self.assertEqual(result['status'], 'already_exited')
        self.assertFalse(result['signaled'])
        sent.assert_not_called()

    def test_timeout_does_not_escalate_to_kill(self):
        with patch('cold_stop.read_process', return_value=self.process), \
             patch('cold_stop.open_pidfd', return_value=99), patch('cold_stop.os.close'), \
             patch('cold_stop.send_term') as sent, patch('cold_stop.wait_pidfd', return_value=False):
            result = module.stop_owned(self.cold, self.pins, 1)
        self.assertEqual(result['status'], 'guard_exit_timeout')
        sent.assert_called_once_with(99)


if __name__ == '__main__':
    unittest.main()
