"""Independent CPU boundary checks of the versioned isinstance-only worker."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
WORKTREES = next(p for p in HERE.parents if p.name == "worktrees")
ROOT = WORKTREES / "benchmark-validation/ripple-inference"
PACKAGE = ROOT / "research/evaluator-isinstance-v001"
sys.path.insert(0, str(PACKAGE))
from context_fixtures import code_cases, parameters


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old = (ROOT / "bench-v3-r3-while/tool_worker.py").read_bytes()
        new = (PACKAGE / "tool_worker.py").read_bytes()
        assert hashlib.sha256(old).hexdigest() == "fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c"
        assert hashlib.sha256(new).hexdigest() == "7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011"
        assert old.replace(b'"all", "any"]', b'"all", "any", "isinstance"]') == new
        assert (PACKAGE / "context_fixtures.py").read_bytes() == (ROOT / "context-matrix-v001/context_fixtures.py").read_bytes()
        cls.new = load(PACKAGE / "oracle.py", "isinstance_oracle")
        cls.old = load(ROOT / "context-matrix-v001/oracle.py", "original_context_oracle")
        cls.source = f'''def invoice(lines, region, member):
    if not isinstance(lines, list):
        raise TypeError("lines")
    data = {parameters("coding", 99)!r}
    subtotal = 0
    weight = 0
    for sku, count in lines:
        subtotal += data['catalog'][sku]['price'] * count
        weight += data['catalog'][sku]['weight'] * count
    discount = subtotal * data['member_percent'] // 100 if member else 0
    rule = data['regions'][region]
    shipping = 0 if weight == 0 or subtotal-discount >= rule['free'] else rule['base'] + rule['unit'] * weight
    return dict(subtotal=subtotal, discount=discount, shipping=shipping, total=subtotal-discount+shipping)
'''

    def check(self, source, oracle=None):
        return (oracle or self.new).check("repository_coding-99", source, "stop", HERE)

    def test_only_isinstance_extension_accepts_unchanged96_case_contract(self):
        self.assertEqual(len(code_cases(99)), 96)
        old, new = self.check(self.source, self.old), self.check(self.source)
        self.assertFalse(old["pass"])
        self.assertIn("safe builtins", old["tests"]["error"])
        self.assertTrue(new["pass"])
        self.assertTrue(new["integer_output_contract_pass"])
        self.assertEqual(old["cases_sha256"], new["cases_sha256"])

    def test_float_and_boolean_outputs_still_fail_exact_integer_contract(self):
        for before, after in [("subtotal=subtotal,", "subtotal=subtotal * 1.0,"), ("discount=discount,", "discount=discount if discount else False,")]:
            with self.subTest(after=after):
                value = self.check(self.source.replace(before, after))
                self.assertTrue(value["tests"]["pass"])
                self.assertFalse(value["integer_output_contract_pass"])
                self.assertFalse(value["pass"])

    def test_import_attribute_class_dunder_and_io_remain_rejected(self):
        for source in ["import os\n" + self.source, "def invoice(lines, region, member):\n    return lines.__class__", "class Escape:\n    pass", "def invoice(lines, region, member):\n    return __builtins__", "def invoice(lines, region, member):\n    return open('never-opened')"]:
            with self.subTest(source=source[:40]):
                value = self.check(source)
                self.assertFalse(value["pass"])
                self.assertIn("error", value["tests"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
