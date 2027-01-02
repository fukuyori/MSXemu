"""Functional comparisons against the unmodified single-step AY. MIT 2026 fukuyori."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import ay_batch
import ay_period


ROOT = ay_batch.ROOT
VENDOR = Path('vendor/forth-sigma')
BASE = ROOT / 'build' / 'batch4470'
CHANGED = (VENDOR / 'ay.fs', VENDOR / 'ORIGIN.md', Path('src/state.fs'))

PROBE = r"""
INCLUDE vendor/forth-sigma/ay.fs
VARIABLE OUT-FILE
CREATE PCM-BLOCK 8192 ALLOT
: EMIT-BLOCK ( addr n -- ) OUT-FILE @ WRITE-FILE THROW ;
: EMIT-CELL ( addr -- ) 1 CELLS EMIT-BLOCK ;
: RECORD-STATE ( -- )
  ZX-TONE-COUNT 3 CELLS EMIT-BLOCK ZX-TONE-HIGH 3 CELLS EMIT-BLOCK
  ZX-LFSR EMIT-CELL ZX-NOISE-COUNT EMIT-CELL ZX-NOISE-HALF EMIT-CELL
  ZX-ENV-STEP EMIT-CELL ZX-ENV-COUNT EMIT-CELL ZX-ENV-ATTACK EMIT-CELL
  ZX-ENV-HOLDING EMIT-CELL ZX-CYCLE EMIT-CELL ZX-DIV EMIT-CELL ZX-FRACTION EMIT-CELL
  3 0 DO I ZX-CHANNEL PCM-BLOCK ! PCM-BLOCK EMIT-CELL LOOP ;
: RESET-AY ( -- )
  1 ZX-MODEL! ZX-RESET REFERENCE? ZX-SLOW ! 3579545 ZX-CPU !
  1 ZX-NOISE-HALF ! 31 6 ZX-REG-STORE 56 7 ZX-REG-STORE
  15 8 ZX-REG-STORE 12 9 ZX-REG-STORE 10 10 ZX-REG-STORE ;
: EDGE { period high count -- }
  66 0 DO
    RESET-AY period 0 ZX-REG-STORE 1 2 ZX-REG-STORE 0 4 ZX-REG-STORE
    high ZX-TONE-HIGH ! count ZX-TONE-COUNT !
    I 16 * ZX-RAW-RUN RECORD-STATE
  LOOP ;
: BOUNDARIES ( -- )
  4 0 DO 2 -1 DO
    J I 0 EDGE J I 4095 EDGE
  LOOP LOOP
  RESET-AY 255 0 ZX-REG-STORE 15 1 ZX-REG-STORE
  65519 ZX-RAW-RUN RECORD-STATE
  0 0 ZX-REG-STORE 0 1 ZX-REG-STORE
  1 ZX-RAW-RUN RECORD-STATE 32 ZX-RAW-RUN RECORD-STATE
  15 ZX-RAW-RUN RECORD-STATE 1 ZX-RAW-RUN RECORD-STATE ;
: STREAM ( shape -- )
  RESET-AY
  13 ZX-REG-STORE 7 11 ZX-REG-STORE 16 8 ZX-REG-STORE
  0 7 ZX-REG-STORE 137 2 ZX-REG-STORE 3 4 ZX-REG-STORE
  1 0 15 ZX-AY-EVENT! 127 0 16 ZX-AY-EVENT! 0 0 16 ZX-AY-EVENT!
  0 2 75 ZX-AY-EVENT! 0 4 145 ZX-AY-EVENT!
  1 6 158 ZX-AY-EVENT! 0 11 163 ZX-AY-EVENT!
  31 6 3200 ZX-AY-EVENT! 5 11 3275 ZX-AY-EVENT!
  0 7 4011 ZX-AY-EVENT! 63 7 4567 ZX-AY-EVENT! 0 7 5189 ZX-AY-EVENT!
  255 4 8120 ZX-AY-EVENT! 15 5 8121 ZX-AY-EVENT!
  1 4 9856 ZX-AY-EVENT! 0 5 9856 ZX-AY-EVENT!
  PCM-BLOCK 4096 ZX-RENDER PCM-BLOCK 8192 EMIT-BLOCK RECORD-STATE ;
: RUN-PROBE ( -- )
  S" probe.bin" W/O BIN CREATE-FILE THROW OUT-FILE !
  BOUNDARIES 16 0 DO I STREAM LOOP
  OUT-FILE @ CLOSE-FILE THROW
  RESET-AY 12 ZX-STEP-LIMIT . .S ;
RUN-PROBE BYE
"""


class TestBatch(unittest.TestCase):
    def setUp(self):
        BASE.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=BASE)
        self.addCleanup(tmp.cleanup)
        # `trial` is the product. `plain` steps every clock and derives each period.
        self.trial, self.plain = Path(tmp.name) / 'trial', Path(tmp.name) / 'plain'
        for root in (self.trial, self.plain):
            (root / VENDOR).mkdir(parents=True)
            (root / 'src').mkdir()
            for filename in ('ay.fs', 'zx-ay-levels.fs', 'LICENSE', 'ORIGIN.md'):
                shutil.copyfile(ROOT / VENDOR / filename, root / VENDOR / filename)
            shutil.copyfile(ROOT / 'src/state.fs', root / 'src/state.fs')
        ay_period.revert(self.plain)
        ay_batch.revert(self.plain)

    def run_probe(self, root, reference, limit):
        script = root / 'probe.fs'
        script.write_text(f'{int(reference)} CONSTANT REFERENCE?\n' + PROBE, encoding='utf8')
        result = subprocess.run([os.environ.get('SIGMA', 'sigma'), script.name], cwd=root,
                                capture_output=True, timeout=45, text=True, encoding='utf8',
                                errors='replace')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.split(), [limit, '<0>'])
        output = root / 'probe.bin'
        data = output.read_bytes()
        output.unlink()
        self.assertEqual(len(data), (66 * 4 * 3 * 2 + 5 + 16) * 19 * 8 + 16 * 8192)
        return data

    def same(self, expected, actual):
        if expected != actual:
            index = next(i for i, (a, b) in enumerate(zip(expected, actual)) if a != b)
            self.fail(f'first difference at byte {index}: {expected[index]} != {actual[index]}')

    def test_state_and_pcm(self):
        expected = self.run_probe(self.plain, True, '1')
        self.same(expected, self.run_probe(self.trial, False, '12'))
        ay_batch.apply(self.plain)
        self.same(expected, self.run_probe(self.plain, False, '12'))

    def test_restrict_patch_and_retain_license(self):
        def texts(root):
            return [(root / name).read_text(encoding='utf8') for name in CHANGED]

        for change in (ay_batch.apply, ay_batch.revert):
            with self.assertRaises(ValueError):
                change(ROOT)
        self.assertFalse(any('#447' in text or 'ZX-PERIODS' in text for text in texts(self.plain)))
        with self.assertRaises(ValueError):
            ay_batch.revert(self.plain)
        ay_batch.apply(self.plain)
        with self.assertRaises(ValueError):
            ay_batch.apply(self.plain)
        self.assertIn('#4470', (self.plain / VENDOR / 'ORIGIN.md').read_text(encoding='utf8'))
        ay_period.apply(self.plain)
        self.assertEqual(texts(self.plain), texts(self.trial))
        self.assertEqual((ROOT / VENDOR / 'LICENSE').read_bytes(),
                         (self.trial / VENDOR / 'LICENSE').read_bytes())


if __name__ == '__main__':
    unittest.main()
