"""Functional checks for the synthetic performance inputs, without timing."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from perf_inputs import CASES, setup


ROOT = Path(__file__).resolve().parents[1]


class PerformanceInputs(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(json.loads(json.dumps(CASES)), CASES)
        self.assertEqual(len(CASES), 12)
        for machine in ("msx1", "msx2", "msx2+"):
            cases = [c for c in CASES.values() if c["machine"] == machine]
            self.assertEqual({c["psg"] for c in cases},
                             {"guest", "sustain", "period-zero", "rewrite"})
            self.assertEqual({c["video"] for c in cases},
                             {"ntsc"} if machine == "msx1" else {"ntsc", "pal"})
        with self.assertRaises(KeyError):
            setup("unknown")

    def test_frames(self):
        for name, spec in CASES.items():
            with self.subTest(name=name):
                self.assertTrue((ROOT / spec["rom"]).is_file(), "run python tests/generate_fixtures.py")
                with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
                    self.check_case(name, spec, Path(directory))

    def check_case(self, name, spec, directory):
        path = directory.relative_to(ROOT).as_posix()
        source = setup(name) + f'''
: REPORT ( -- )
  VFRAMES @ . FRAME-LINES . MACHINE @ IF ACTIVE-LINES ELSE 192 THEN .
  0 ZX-R@ . 2 ZX-R@ . 4 ZX-R@ . MUSIC-LAST @ . PALREG 12 + C@ . PCM# @ . CR ;
: DUMP-PIXELS ( addr len -- )
  W/O BIN CREATE-FILE THROW >R
  PICTURE MACHINE @ IF 108544 ELSE 49152 THEN R@ WRITE-FILE THROW
  R> CLOSE-FILE THROW ;
PERF-FRAME PERF-FRAME REPORT S" {path}/a.bin" DUMP-PIXELS
S" {path}/base.mss" MSX-SAVE
PERF-FRAME REPORT S" {path}/b.bin" DUMP-PIXELS
S" {path}/direct.mss" MSX-SAVE
S" {path}/base.mss" MSX-LOAD PERF-FRAME S" {path}/resumed.mss" MSX-SAVE
.S BYE
'''
        script = directory / "check.fs"
        script.write_text(source, encoding="utf-8")
        child = subprocess.run([os.environ.get("SIGMA", "sigma"), str(script.relative_to(ROOT))],
                               cwd=ROOT, capture_output=True, timeout=30, text=True,
                               encoding="utf-8", errors="replace")
        self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
        a, b, stack = child.stdout.strip().splitlines()
        self.assertEqual(stack.strip(), "<0>")
        self.assertEqual((directory / "direct.mss").read_bytes(),
                         (directory / "resumed.mss").read_bytes())
        before, after = [list(map(int, line.split())) for line in (a, b)]
        self.assertEqual([before[0], after[0]], [2, 3])
        for row in (before, after):
            self.assertEqual(row[1], 313 if spec["video"] == "pal" else 262)
            self.assertGreater(row[8], 0)
        if spec["screen"] == "demo":
            return  # The demo sets its final display mode after C-BIOS boots.

        pictures = [(directory / file).read_bytes() for file in ("a.bin", "b.bin")]
        self.assertEqual(after[2], spec["lines"])
        if spec["screen"] == "static":
            self.assertEqual(pictures[0], pictures[1])
            self.assertEqual(after[3:6], [180, 127, 0 if spec["psg"] == "period-zero" else 96])
        else:
            self.assertNotEqual(before[3], after[3])
            width = 256 if spec["machine"] == "msx1" else 512
            for y in range(spec["lines"]):
                row = slice(y * width, (y + 1) * width)
                self.assertNotEqual(pictures[0][row], pictures[1][row], f"row {y}")
            if width == 512:
                self.assertNotEqual(before[7], after[7])
        self.assertEqual(bool(before[6] or after[6]), spec["fm"])


if __name__ == "__main__":
    unittest.main()
