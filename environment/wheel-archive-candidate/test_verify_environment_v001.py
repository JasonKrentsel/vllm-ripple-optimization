import copy
import csv
import importlib.metadata
from pathlib import Path
import tempfile
import unittest

from verify_environment_v001 import compare, inspect_distribution, sha


class EnvironmentVerifierTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parent / 'test-temp'
        root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(self.temp.cleanup)
        self.prefix = Path(self.temp.name)
        dist_info = self.prefix / 'lib' / 'site-packages' / 'demo_pkg-1.2.dist-info'
        dist_info.mkdir(parents=True)
        metadata = b'Metadata-Version: 2.1\r\nName: Demo_Pkg\r\nVersion: 1.2\r\n'
        wheel = b'Wheel-Version: 1.0\nTag: py3-none-any\n'
        (dist_info / 'METADATA').write_bytes(metadata)
        (dist_info / 'WHEEL').write_bytes(wheel)
        with (dist_info / 'RECORD').open('w', newline='') as stream:
            writer = csv.writer(stream)
            for name in ('METADATA', 'WHEEL', 'RECORD'):
                writer.writerow([dist_info.name + '/' + name, '', ''])
        self.dist = importlib.metadata.PathDistribution(dist_info)
        self.expected = [{'name': 'demo-pkg', 'version': '1.2',
                          'METADATA_sha256': sha(metadata.replace(b'\r\n', b'\n')),
                          'WHEEL_sha256': sha(wheel)}]

    def test_canonical_names_and_crlf_text_hashes_match(self):
        row = inspect_distribution(self.dist, self.prefix)
        self.assertEqual(compare(self.expected, [row], 1), [])
        self.assertNotEqual(row['metadata']['METADATA']['raw_sha256'], row['metadata']['METADATA']['text_sha256'])

    def test_missing_extra_duplicate_and_wrong_version_fail(self):
        row = inspect_distribution(self.dist, self.prefix)
        cases = [[], [row, copy.deepcopy(row)], [dict(row, name='unknown')], [dict(row, version='1.3')]]
        for observed in cases:
            with self.subTest(observed=observed):
                self.assertTrue(compare(self.expected, observed, 1))

    def test_real_metadata_difference_fails(self):
        row = inspect_distribution(self.dist, self.prefix)
        row['metadata']['METADATA']['text_sha256'] = '0' * 64
        self.assertTrue(any('METADATA text hash mismatch' in error for error in compare(self.expected, [row], 1)))

    def test_external_package_root_fails(self):
        with self.assertRaisesRegex(ValueError, 'outside expected venv'):
            inspect_distribution(self.dist, self.prefix / 'different-venv')

    def test_missing_record_entry_fails(self):
        record = self.dist.locate_file('demo_pkg-1.2.dist-info/RECORD')
        Path(record).write_text('demo_pkg-1.2.dist-info/RECORD,,\n')
        with self.assertRaisesRegex(ValueError, 'ambiguous/missing WHEEL'):
            inspect_distribution(self.dist, self.prefix)


if __name__ == '__main__':
    unittest.main()
