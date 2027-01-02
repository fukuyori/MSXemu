"""Check tone period writes, reset and restore. MIT 2026 fukuyori."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import ay_batch
import ay_period
from ay_period import ROOT

CHECK = r"""
INCLUDE src/msx.fs
ALSO Z80 ALSO MSX DEFINITIONS DECIMAL
: EXPECT 0= IF -24 THROW THEN ;
: ALL-PERIODS 3 0 DO I ZX-TONE-PERIOD I ZX-CALC-PERIOD = EXPECT LOOP ;
: CHECK-WRITES
  3 0 DO
    4096 0 DO
      I 255 AND J 2* PSG-STORE ALL-PERIODS
      I 8 RSHIFT 240 OR J 2* 1+ PSG-STORE ALL-PERIODS
      J ZX-TONE-PERIOD I 1 MAX = EXPECT
    LOOP
  LOOP
  PSG-RESET ALL-PERIODS
  3 0 DO I ZX-TONE-PERIOD 1 = EXPECT LOOP ;
2 MACHINE ! LOAD-CBIOS MSX-RESET CHECK-WRITES NEXT-SAMPLE
240 ZX-REGS 1 CELLS + ! 255 ZX-REGS 3 CELLS + ! 241 ZX-REGS 5 CELLS + !
255 2 PSG-STORE 7 4 PSG-STORE
S" raw.mss" MSX-SAVE
PSG-RESET 123 0 PSG-STORE S" raw.mss" MSX-LOAD
ALL-PERIODS
0 ZX-TONE-PERIOD 1 = EXPECT 1 ZX-TONE-PERIOD 4095 = EXPECT 2 ZX-TONE-PERIOD 263 = EXPECT
1 ZX-R@ 240 = EXPECT 3 ZX-R@ 255 = EXPECT 5 ZX-R@ 241 = EXPECT
S" restored.mss" MSX-SAVE .S BYE
"""


class TestPeriod(unittest.TestCase):
    def test_guard(self):
        for change in (ay_period.apply, ay_period.revert):
            with self.assertRaises(ValueError):
                change(ROOT)

    def test_periods(self):
        (ROOT / 'build').mkdir(exist_ok=True)
        for batch in (False, True):
            with self.subTest(batch=batch), tempfile.TemporaryDirectory(dir=ROOT / 'build') as tmp:
                root = Path(tmp)
                for name in ('vendor', 'src', 'firmware'):
                    shutil.copytree(ROOT / name, root / name)
                # The product has both changes. Rebuild the cache alone without batching.
                if not batch:
                    ay_period.revert(root)
                    ay_batch.revert(root)
                    ay_period.apply(root)
                with self.assertRaises(ValueError):
                    ay_period.apply(root)
                (root / 'check.fs').write_text(CHECK, encoding='utf8')
                result = subprocess.run([os.environ.get('SIGMA', 'sigma'), 'check.fs'], cwd=root,
                                        capture_output=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue(result.stdout.strip().endswith(b'<0>'), result.stdout + result.stderr)
                self.assertTrue((root / 'raw.mss').read_bytes() == (root / 'restored.mss').read_bytes())


if __name__ == '__main__':
    unittest.main()
