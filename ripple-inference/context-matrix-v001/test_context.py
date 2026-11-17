import json
import hashlib
from pathlib import Path
import tempfile
import unittest

from context_fixtures import CAP, TARGETS, code_cases, general_expected, invoice_expected, messages, parameters
from oracle import check
from prepare import fit
from verify import verify


class ToyTokenizer:
    def apply_chat_template(self, rows, **kwargs):
        return {"input_ids": list(range(len(rows[0]["content"]) // 4 + 8)), "attention_mask": []}


class ContextTests(unittest.TestCase):
    def test_source_lock_refuses_changed_or_missing_sources(self):
        worker = Path(__file__).resolve().parent.parent / 'bench-v3-r3-while/tool_worker.py'
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            (root / 'context-matrix-v001').mkdir()
            (root / 'bench-v3-r3-while').mkdir()
            target = root / 'bench-v3-r3-while/tool_worker.py'
            target.write_bytes(worker.read_bytes())
            lock = root / 'context-matrix-v001/source-lock.json'
            lock.write_text(json.dumps({'files': {'bench-v3-r3-while/tool_worker.py': hashlib.sha256(target.read_bytes()).hexdigest()}}))
            digest = hashlib.sha256(lock.read_bytes()).hexdigest()
            self.assertTrue(verify(root, digest)['pass'])
            with self.assertRaises(ValueError):
                verify(root, '0' * 64)
            target.write_bytes(target.read_bytes() + b'\n')
            with self.assertRaises(ValueError):
                verify(root, digest)
            target.unlink()
            with self.assertRaises(OSError):
                verify(root, digest)

    def test_all_context_sizes_and_independent_inputs(self):
        for category in ("general", "coding"):
            for target in TARGETS.values():
                result, size = fit(ToyTokenizer(), category, 41, target)
                self.assertLessEqual(size, target)
                self.assertLessEqual(target - size, 128)
                self.assertLessEqual(size + CAP, 131072)
                self.assertNotEqual(result, messages(category, 42, 0))

    def test_distributed_document_integrity(self):
        text = messages("general", 99, 1000)[0]["content"]
        rows = [json.loads(line[len("ACCOUNT "):]) for line in text.splitlines() if line.startswith("ACCOUNT ")]
        targets = [row for row in rows if row["id"].startswith("A")]
        self.assertEqual(targets, parameters("general", 99)["rows"])
        positions = [i for i, row in enumerate(rows) if row["id"].startswith("A")]
        self.assertLess(positions[0], len(rows) // 10)
        self.assertGreater(positions[-1], len(rows) * 9 // 10)
        self.assertEqual(len(rows), 1048)

    def test_json_oracle_and_wrong_or_duplicate_answers(self):
        answer = general_expected(99)
        self.assertTrue(check("distributed_general-99", json.dumps(answer), "stop")["pass"])
        answer["total_quota"] += 1
        self.assertFalse(check("distributed_general-99", json.dumps(answer), "stop")["pass"])
        with self.assertRaises(ValueError):
            check("distributed_general-99", '{"accounts":[],"accounts":[]}', "stop")
        self.assertEqual(check("distributed_general-99", "", "length")["status"], "inconclusive")

    def test_independent_arithmetic_edge_cases(self):
        data = {"catalog": {"X": {"price": 101, "weight": 2}}, "regions": {"N": {"base": 10, "unit": 3, "free": 200}}, "member_percent": 7}
        self.assertEqual(invoice_expected(data, [["X", 1]], "N", True), {"subtotal": 101, "discount": 7, "shipping": 16, "total": 110})
        self.assertEqual(invoice_expected(data, [["X", 1], ["X", 1]], "N", False), {"subtotal": 202, "discount": 0, "shipping": 0, "total": 202})
        self.assertEqual(invoice_expected(data, [], "N", True), {"subtotal": 0, "discount": 0, "shipping": 0, "total": 0})

    def test_executable_code_oracle(self):
        data = parameters("coding", 99)
        source = f'''def invoice(lines, region, member):
    data = {data!r}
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
        self.assertEqual(len(code_cases(99)), 96)
        self.assertTrue(check("repository_coding-99", source, "stop")["pass"])
        float_result = check("repository_coding-99", source.replace("subtotal=subtotal,", "subtotal=subtotal * 1.0,"), "stop")
        self.assertTrue(float_result["tests"]["pass"])
        self.assertFalse(float_result["integer_output_contract_pass"])
        self.assertFalse(float_result["pass"])
        bool_result = check("repository_coding-99", source.replace("discount=discount,", "discount=discount if discount else False,"), "stop")
        self.assertTrue(bool_result["tests"]["pass"])
        self.assertFalse(bool_result["pass"])
        self.assertFalse(check("repository_coding-99", source.replace("subtotal +=", "subtotal -="), "stop")["pass"])
        self.assertFalse(check("repository_coding-99", "import os\n" + source, "stop")["pass"])


if __name__ == "__main__":
    unittest.main()
