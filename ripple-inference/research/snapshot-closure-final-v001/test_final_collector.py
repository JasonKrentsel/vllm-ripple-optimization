import json
from pathlib import Path
import sys
import tarfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'snapshot-closure-context-v001'))
import test_collector as prior


class FinalCollectorTests(prior.CollectorTests):
    def test_final_lock_uses_deployment_root_and_keeps_source_bytes(self):
        package = self.root / 'final-validation-v001'
        package.mkdir()
        dependency = self.root / 'final-case.txt'
        data = b'final root source\r\n'
        dependency.write_bytes(data)
        (package / 'source-lock.json').write_text(json.dumps({'files': {'final-case.txt': prior.sha(data)}}))
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        with tarfile.open(self.run / 'inputs-snapshot.tar') as archive:
            self.assertEqual(archive.extractfile('final-case.txt').read(), data)


if __name__ == '__main__':
    unittest.main(verbosity=2)
