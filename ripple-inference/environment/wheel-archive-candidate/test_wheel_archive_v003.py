import hashlib
import importlib.metadata
from pathlib import Path
import tempfile
import unittest
import zipfile

from wheel_archive_v003 import digest, verify_wheel


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ArchiveMetadataTests(unittest.TestCase):
    def setUp(self):
        owned_temp = Path(__file__).resolve().parent / 'test-temp'
        owned_temp.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=owned_temp)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def build(self, raw_metadata, expected_text=None):
        wheel_metadata = b'Wheel-Version: 1.0\nTag: py3-none-any\n'
        path = self.root / 'synthetic-1.0-py3-none-any.whl'
        dist_info = self.root / 'synthetic-1.0.dist-info'
        dist_info.mkdir(exist_ok=True)
        (dist_info / 'METADATA').write_bytes(raw_metadata)
        (dist_info / 'WHEEL').write_bytes(wheel_metadata)
        dist = importlib.metadata.PathDistribution(dist_info)
        # Independent oracle: the original recorder's actual read_text/encode API.
        recorded = dist.read_text('METADATA').encode()
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('synthetic-1.0.dist-info/METADATA', raw_metadata)
            archive.writestr('synthetic-1.0.dist-info/WHEEL', wheel_metadata)
        archive_sha = digest(path)
        row = {
            'name': 'synthetic', 'version': '1.0',
            'selected': {'sha256': archive_sha, 'url': 'https://example.invalid/test.whl'},
            'allowed_archive_sha256': [archive_sha],
            'installed_WHEEL_metadata_sha256': sha(wheel_metadata),
            'installed_METADATA_sha256': sha(recorded if expected_text is None else expected_text),
        }
        return path, row

    def test_crlf_only_difference_matches_original_recorder_and_reports_both(self):
        raw = b'Metadata-Version: 2.1\r\nName: synthetic\r\nVersion: 1.0\r\n'
        path, row = self.build(raw)
        result = verify_wheel(path, row)
        check = result['metadata_checks']['METADATA']
        self.assertEqual(check['raw_sha256'], sha(raw))
        self.assertEqual(check['text_sha256'], sha(raw.replace(b'\r\n', b'\n')))
        self.assertNotEqual(check['raw_sha256'], check['text_sha256'])
        self.assertTrue(check['newline_normalization_changed_bytes'])
        self.assertEqual(check['match_mode'], 'utf8_universal_newlines_text_sha256')
        self.assertEqual(result['sha256'], row['selected']['sha256'])

    def test_actual_metadata_change_fails_even_when_archive_hash_is_authorized(self):
        raw = b'Metadata-Version: 2.1\r\nName: changed\r\nVersion: 1.0\r\n'
        expected = b'Metadata-Version: 2.1\nName: synthetic\nVersion: 1.0\n'
        path, row = self.build(raw, expected)
        with self.assertRaisesRegex(ValueError, 'metadata text differs'):
            verify_wheel(path, row)

    def test_archive_corruption_fails_before_metadata_comparison(self):
        path, row = self.build(b'Name: synthetic\r\n')
        path.write_bytes(path.read_bytes() + b'changed')
        with self.assertRaisesRegex(ValueError, 'archive hash mismatch'):
            verify_wheel(path, row)

    def test_lf_and_bare_cr_follow_original_read_text_semantics(self):
        for raw in (b'Name: synthetic\n', b'Name: synthetic\r'):
            with self.subTest(raw=raw):
                path, row = self.build(raw)
                check = verify_wheel(path, row)['metadata_checks']['METADATA']
                self.assertEqual(check['text_sha256'], row['installed_METADATA_sha256'])

    def test_whitespace_is_not_stripped(self):
        path, row = self.build(b'Name: synthetic \r\n', b'Name: synthetic\n')
        with self.assertRaisesRegex(ValueError, 'metadata text differs'):
            verify_wheel(path, row)

    def test_raw_hash_is_not_an_alternative_to_required_text_hash(self):
        raw = b'Name: synthetic\r\n'
        path, row = self.build(raw, raw)
        with self.assertRaisesRegex(ValueError, 'metadata text differs'):
            verify_wheel(path, row)

    def test_nested_vendored_metadata_is_not_primary_metadata(self):
        path, row = self.build(b'Name: synthetic\r\nVersion: 1.0\r\n')
        with zipfile.ZipFile(path, 'a') as archive:
            archive.writestr('synthetic/_vendor/vendor-2.0.dist-info/METADATA', b'Name: vendor\nVersion: 2.0\n')
            archive.writestr('synthetic/_vendor/vendor-2.0.dist-info/WHEEL', b'Wheel-Version: 1.0\n')
        row['selected']['sha256'] = digest(path)
        row['allowed_archive_sha256'] = [digest(path)]
        checked = verify_wheel(path, row)
        self.assertEqual(checked['metadata_checks']['METADATA']['member'], 'synthetic-1.0.dist-info/METADATA')

    def test_multiple_top_level_dist_info_directories_are_rejected(self):
        path, row = self.build(b'Name: synthetic\r\n')
        with zipfile.ZipFile(path, 'a') as archive:
            archive.writestr('other-2.0.dist-info/METADATA', b'Name: other\n')
        row['selected']['sha256'] = digest(path)
        row['allowed_archive_sha256'] = [digest(path)]
        with self.assertRaisesRegex(ValueError, 'exactly one top-level'):
            verify_wheel(path, row)

    def test_primary_package_version_must_match_catalog(self):
        path, row = self.build(b'Name: synthetic\r\n')
        row['version'] = '2.0'
        with self.assertRaisesRegex(ValueError, 'package/version mismatch'):
            verify_wheel(path, row)


if __name__ == '__main__':
    unittest.main()
