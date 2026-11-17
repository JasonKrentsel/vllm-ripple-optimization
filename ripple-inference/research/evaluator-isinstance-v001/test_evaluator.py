import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import oracle
from context_fixtures import parameters

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = ROOT / 'bench-v3-r3-while/tool_worker.py'
NEW = HERE / 'tool_worker.py'


def worker(path, code, timeout=3):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
        root = Path(directory)
        (root / 'code.py').write_text(code)
        (root / 'tests.json').write_text(json.dumps({'function': 'check', 'cases': [{'args': ['x'], 'expected': 1}]}))
        result = subprocess.run([sys.executable, '-I', '-S', str(path), str(root / 'tests.json'), str(root / 'code.py')],
                                capture_output=True, text=True, timeout=timeout)
        return json.loads(result.stdout)


def invoice_source(seed=77):
    data = parameters('coding', seed)
    return f'''def invoice(lines, region, member):
    data = {data!r}
    rule = data['regions'][region] if isinstance(region, str) else region
    subtotal = 0
    weight = 0
    for sku, quantity in lines:
        subtotal += data['catalog'][sku]['price'] * quantity
        weight += data['catalog'][sku]['weight'] * quantity
    discount = subtotal * data['member_percent'] // 100 if member else 0
    shipping = 0 if weight == 0 or subtotal - discount >= rule['free'] else rule['base'] + rule['unit'] * weight
    return dict(subtotal=subtotal, discount=discount, shipping=shipping, total=subtotal-discount+shipping)
'''


class EvaluatorTests(unittest.TestCase):
    def test_exact_worker_delta_only_isinstance(self):
        old = OLD.read_bytes()
        self.assertEqual(hashlib.sha256(old).hexdigest(), 'fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c')
        self.assertEqual(NEW.read_bytes(), old.replace(b'"enumerate", "zip", "reversed", "all", "any"]', b'"enumerate", "zip", "reversed", "all", "any", "isinstance"]'))
        self.assertEqual((HERE / 'context_fixtures.py').read_bytes(), (ROOT / 'context-matrix-v001/context_fixtures.py').read_bytes())

    def test_original_rejects_and_new_accepts_legitimate_isinstance(self):
        code = 'def check(value):\n    return 1 if isinstance(value, str) else 0\n'
        self.assertFalse(worker(OLD, code)['pass'])
        self.assertTrue(worker(NEW, code)['pass'])

    def test_96_case_invoice_and_strict_integer_contract(self):
        code = invoice_source()
        result = oracle.check('repository_coding-77', code, 'stop')
        self.assertTrue(result['pass']); self.assertEqual(len(result['tests']['cases']), 96)
        for changed in [code.replace('subtotal=subtotal,', 'subtotal=subtotal * 1.0,'), code.replace('discount=discount,', 'discount=discount if discount else False,')]:
            result = oracle.check('repository_coding-77', changed, 'stop')
            self.assertTrue(result['tests']['pass'])
            self.assertFalse(result['integer_output_contract_pass'])
            self.assertFalse(result['pass'])

    def test_existing_restrictions_remain(self):
        codes = ['import os\ndef check(value):\n    return 1\n',
                 'def check(value):\n    return value.__class__\n',
                 'def check(value):\n    return __import__(value)\n',
                 'class X:\n    pass\ndef check(value):\n    return 1\n',
                 '@str\ndef check(value):\n    return 1\n',
                 'def check(value):\n    return eval(value)\n']
        for code in codes:
            with self.subTest(code=code.splitlines()[0]):
                self.assertFalse(worker(NEW, code)['pass'])

    def test_infinite_loop_parent_timeout_still_applies(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            worker(NEW, 'def check(value):\n    while isinstance(value, str):\n        pass\n', timeout=0.4)

    def test_cap_remains_inconclusive(self):
        self.assertEqual(oracle.check('repository_coding-77', invoice_source(), 'length')['status'], 'inconclusive')


if __name__ == '__main__':
    unittest.main()
