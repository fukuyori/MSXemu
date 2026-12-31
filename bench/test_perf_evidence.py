import json
from pathlib import Path
import unittest

from perf_evidence import snapshot, start_hash

ROOT = Path(__file__).resolve().parents[1]
ROM = 'build/fixtures/demo.rom'
SETUP = f'''INCLUDE src/msx.fs
ALSO Z80 ALSO MSX DEFINITIONS DECIMAL
LOAD-CBIOS S" {ROM}" LOAD-CART MSX-RESET
: PERF-FRAME RUN-FRAME ;
'''


@unittest.skipUnless((ROOT / ROM).is_file(), 'generate fixtures first')
class EvidenceTests(unittest.TestCase):
    def test_manifest(self):
        first = snapshot(ROOT, 'sigma', ROM, SETUP)
        self.assertIn(ROM, first['files'])
        self.assertIn('vendor/forth-sigma/ay.fs', first['files'])
        self.assertIn('src/msx.fs', first['files'])
        self.assertNotIn(ROOT.as_posix(), json.dumps(first))
        self.assertNotEqual(first, snapshot(ROOT, 'sigma', ROM, SETUP + '\n'))

    def test_reproducible_state(self):
        first = start_hash(ROOT, 'sigma', SETUP, 1)
        self.assertEqual(first, start_hash(ROOT, 'sigma', SETUP, 1))
        self.assertNotEqual(first, start_hash(ROOT, 'sigma', SETUP, 2))


if __name__ == '__main__':
    unittest.main()
