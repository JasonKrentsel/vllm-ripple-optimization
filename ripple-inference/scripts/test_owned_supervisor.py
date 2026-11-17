"""Exercise both inline validators without executing either operational CLI."""
import ast
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent


def load_validator(name):
    tree = ast.parse((HERE / name).read_text(encoding='utf-8'))
    function = next(node for node in tree.body
                    if isinstance(node, ast.FunctionDef)
                    and node.name == 'validate_owned_supervisor')
    namespace = {'Path': Path, 'os': os, 're': re, 'json': json}
    exec(compile(ast.Module(body=[function], type_ignores=[]), name, 'exec'),
         namespace)
    return namespace['validate_owned_supervisor'], ast.dump(function)


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=HERE)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.run_id = 'candidate-test-019'
        self.state = {'run_id': self.run_id, 'supervisor_pid': 123}
        self.proc_root = self.root / 'proc'
        self.proc = self.proc_root / '123'
        self.proc.mkdir(parents=True)
        self.python = self.root / 'python3.13'
        self.python.write_text('fixture; never executed')
        self.script = self.root / 'serve_guarded.py'
        self.script.write_text('fixture; never executed')
        self.config = self.root / (self.run_id + '.json')
        self.recorded = self.root / 'runs' / self.run_id / 'config.json'
        self.recorded.parent.mkdir(parents=True)
        content = json.dumps({'run_id': self.run_id, 'memory_limit_bytes': 70})
        self.config.write_text(content)
        self.recorded.write_text(content)
        self.cwd = self.root
        self.exe = self.python
        self.argv = [str(self.python), self.script.name, self.config.name]

    def verify(self, raises=False):
        (self.proc / 'cmdline').write_bytes(
            b'\0'.join(os.fsencode(arg) for arg in self.argv) + b'\0')

        def link(path):
            return str(self.cwd if Path(path).name == 'cwd' else self.exe)

        for name in ('reset_owned_prefix.py', 'stop_run.py'):
            with self.subTest(script=name), patch('os.readlink', side_effect=link):
                validator, _ = load_validator(name)
                if raises:
                    with self.assertRaises((RuntimeError, OSError, ValueError)):
                        validator(self.root, self.run_id, self.state,
                                  self.proc_root)
                else:
                    validator(self.root, self.run_id, self.state, self.proc_root)

    def test_absolute_and_relative_correct_paths(self):
        self.verify()
        self.argv = [str(self.python), str(self.script), str(self.config)]
        self.verify()

    def test_relative_paths_with_wrong_cwd_rejected(self):
        self.cwd = self.root / 'other'
        self.cwd.mkdir()
        self.verify(raises=True)

    def test_other_script_rejected(self):
        other = self.root / 'other.py'
        other.write_text('')
        self.argv[1] = str(other)
        self.verify(raises=True)

    def test_other_config_rejected_even_if_content_matches(self):
        other = self.root / 'other.json'
        other.write_bytes(self.config.read_bytes())
        self.argv[2] = str(other)
        self.verify(raises=True)

    def test_config_content_mismatch_rejected(self):
        self.config.write_text(json.dumps({'run_id': self.run_id,
                                           'memory_limit_bytes': 71}))
        self.verify(raises=True)

    def test_interpreter_and_extra_argument_rejected(self):
        self.exe = self.root / 'different-python'
        self.exe.write_text('')
        self.verify(raises=True)
        self.exe = self.python
        self.argv.append('--another-config')
        self.verify(raises=True)

    def test_wrong_state_run_and_pid_rejected(self):
        self.state['run_id'] = 'different'
        self.verify(raises=True)
        self.state['run_id'] = self.run_id
        self.state['supervisor_pid'] = True
        self.verify(raises=True)

    def test_both_operational_validators_are_identical(self):
        self.assertEqual(load_validator('reset_owned_prefix.py')[1],
                         load_validator('stop_run.py')[1])


if __name__ == '__main__':
    unittest.main()
