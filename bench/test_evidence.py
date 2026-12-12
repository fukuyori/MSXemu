"""Evidence failures: detect modified/missing files and changed run inputs."""
from pathlib import Path
import tempfile
import unittest

from evidence import identify, verify


class Evidence(unittest.TestCase):
    def test_modified_missing_and_run_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'source.fs'
            path.write_bytes(b'original')
            snapshot = {'files': {'source': identify(path)}, 'inputs': {}}
            result = {'before': snapshot, 'after': snapshot, 'artifacts': {}}
            self.assertEqual(verify(result), (1, []))
            path.write_bytes(b'altered!')
            self.assertTrue(verify(result)[1])
            path.unlink()
            self.assertTrue(verify(result)[1])
            path.write_bytes(b'original')
            result['after'] = {'files': {}, 'inputs': {}}
            self.assertIn('run inputs/sources changed during execution', verify(result)[1])


if __name__ == '__main__':
    unittest.main()
