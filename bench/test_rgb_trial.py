"""Exercise RGB cache transitions without timing. MIT 2026 fukuyori."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from rgb_trial import EDITS, ROOT, apply, revert

CHECK = r"""
INCLUDE src/msx.fs
ALSO Z80 ALSO MSX DEFINITIONS DECIMAL
: REQUIRE-RC 0= IF -24 THROW THEN ;
CREATE EXPECTED-RGB 2048 ALLOT
: ROW-CHECK { n table | row rgb -- }
 PICTURE n 512 * + TO row RGB-PICTURE n 2048 * + TO rgb
 row EXPECTED-RGB table INDEX-RGB
 rgb 2048 ERASE row rgb table RC-INDEX
 rgb 2048 EXPECTED-RGB 2048 COMPARE 0= REQUIRE-RC ;
: CHECK-CACHE
 2 MACHINE ! V2-RESET PICTURE 108544 ERASE
 211 V2-RGB ROW-CHECK 211 V2-RGB ROW-CHECK RC-HITS @ 1 = REQUIRE-RC
 15 PICTURE 108543 + C! 211 V2-RGB ROW-CHECK RC-HITS @ 1 = REQUIRE-RC
 211 G7-RGB ROW-CHECK 211 V2-RGB ROW-CHECK RC-HITS @ 1 = REQUIRE-RC
 0 PALREG 30 + C! 15 PAL-RGB! 211 V2-RGB ROW-CHECK RC-HITS @ 1 = REQUIRE-RC
 15 PAL-RGB! 211 V2-RGB ROW-CHECK RC-HITS @ 2 = REQUIRE-RC
 2147483647 RC-GEN ! 1 PALREG 30 + C! 15 PAL-RGB!
 RC-GEN @ 1 = RC-TAGS 211 CELLS + @ 0= AND REQUIRE-RC
 0 V2-RGB ROW-CHECK PAL-ALL RC-TAGS @ 0= REQUIRE-RC
 0 V2-RGB ROW-CHECK 128 9 V2-REG! RC-TAGS @ 0= REQUIRE-RC
 0 V2-RGB ROW-CHECK V2-RESET RC-TAGS @ 0= REQUIRE-RC
 6 0 V2-REG! 64 1 V2-REG! 2 8 V2-REG! 128 9 V2-REG!
 VRAM 27136 100 FILL 2 25 V2-REG!
 0 V3-LINE 0 V3-LINE RC-HITS @ 1 = REQUIRE-RC
 RC-OUT L@ BACK-RGB <> RGB-PICTURE L@ BACK-RGB = AND REQUIRE-RC
 0 25 V2-REG! 0 V3-LINE RGB-PICTURE L@ BACK-RGB <> REQUIRE-RC
 RC-CLEAR
 424 0 DO I 15 AND PICTURE C! 0 V2-RGB ROW-CHECK LOOP
 RC-SKIP @ 1696 = REQUIRE-RC
 1696 0 DO 3 PICTURE C! 0 V2-RGB ROW-CHECK LOOP
 RC-SKIP @ 0= RC-ROWS @ 0= AND REQUIRE-RC
 425 0 DO 0 V2-RGB ROW-CHECK LOOP
 RC-HITS @ 1 = RC-SKIP @ 0= AND REQUIRE-RC
 \ A register change drops stored rows but keeps the sample and the pause.
 130 9 V2-REG! RC-TAGS @ 0= RC-ROWS @ 1 = AND RC-HITS @ 1 = AND REQUIRE-RC
 RC-CLEAR
 424 0 DO I 1 AND IF 128 ELSE 130 THEN 9 V2-REG! 0 V2-RGB ROW-CHECK LOOP
 RC-SKIP @ 1696 = REQUIRE-RC
 128 9 V2-REG! 130 9 V2-REG! RC-SKIP @ 1696 = REQUIRE-RC
 0 V2-RGB ROW-CHECK RC-SKIP @ 1695 = REQUIRE-RC
 V2-RESET RC-SKIP @ 0= RC-ROWS @ 0= AND REQUIRE-RC
 7 RC-SKIP ! PAL-ALL RC-SKIP @ 0= REQUIRE-RC ;
CHECK-CACHE .S BYE
"""


class RGBTrial(unittest.TestCase):
    def test_guard(self):
        for change in (apply, revert):
            with self.assertRaises(ValueError):
                change(ROOT)

    def test_transitions(self):
        (ROOT / 'build').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as folder:
            root = Path(folder)
            for name in ('src', 'vendor'):
                shutil.copytree(ROOT / name, root / name)

            def sources():
                return [(root / 'src' / name).read_text(encoding='utf8') for name in EDITS]

            # The product already reuses rows. Removing and restoring must round-trip.
            product = sources()
            with self.assertRaises(ValueError):
                apply(root)
            revert(root)
            self.assertFalse(any('RC-' in source for source in sources()))
            with self.assertRaises(ValueError):
                revert(root)
            apply(root)
            self.assertEqual(sources(), product)
            (root / 'check.fs').write_text(CHECK, encoding='utf8')
            p = subprocess.run(['sigma', 'check.fs'], cwd=root, capture_output=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertTrue(p.stdout.strip().endswith(b'<0>'), p.stdout + p.stderr)


if __name__ == '__main__':
    unittest.main()
