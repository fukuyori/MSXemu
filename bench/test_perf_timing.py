"""Protocol and clock checks; no performance threshold in the smoke test."""
from pathlib import Path
import shutil
import unittest

from perf_timing import measure, _parse_report

ROOT = Path(__file__).resolve().parents[1]


class Report(unittest.TestCase):
    def test_durations_and_dynamic_budget(self):
        report = b"1000 1011 600\n1013 1050 720\nPT-END 36000 0\n"
        result = _parse_report(report, 2, True, 51_000)
        self.assertEqual(result["frame_us"], [11, 37])
        self.assertEqual(result["wall_us"], 50)
        self.assertAlmostEqual(result["budget_us"][0], 1_000_000 / 60)
        self.assertEqual(result["budget_us"][1], 20_000)

    def test_reject_clock_changes_bad_budget_bad_depth_and_truncation(self):
        for row in (b"19 55 100", b"20 20 100", b"20 10 100", b"20 25 0",
                    b"21 30000 100", b"30 31", b""):
            with self.subTest(row=row), self.assertRaises(ValueError):
                _parse_report(b"10 20 100\n" + row + b"\nPT-END 1000 0\n", 2, True, 42_000)
        for report in (b"", b"PT-END 1000 1", b"PT-END 0 0", b"1 2 3\nPT-END 1000 0"):
            with self.subTest(report=report), self.assertRaises(ValueError):
                _parse_report(report, 1, False, 42_000)

    def test_validate_counts_before_launch(self):
        for warmup, frames in [(-1, 1), (0, 0), (1.5, 2), (0, True)]:
            with self.assertRaises(ValueError):
                measure(ROOT, "unused", "", warmup, frames)


@unittest.skipUnless(shutil.which("sigma"), "requires FORTH Sigma")
class Protocol(unittest.TestCase):
    # A synthetic frame exercises the actual Sigma pipes without running a game.
    setup = """INCLUDE src/msx.fs
ALSO Z80 ALSO MSX
: PERF-FRAME ( -- ) 1 MS 1 VFRAMES +! FRAME-LINES LINE-TICKS * VSTART +! ;
"""

    def test_two_separate_processes(self):
        normal = measure(ROOT, "sigma", self.setup, 0, 1)
        trace = measure(ROOT, "sigma", self.setup, 1, 2, True)
        self.assertNotIn("frame_us", normal)
        self.assertEqual(len(trace["frame_us"]), 2)
        self.assertEqual(trace["budget_us"], [262 * 228 * 1_000_000 / 3579545] * 2)
        for run in (normal, trace):
            self.assertGreater(run["elapsed_ns"], 0)
            self.assertGreater(run["empty_ns"], 0)
            self.assertFalse((ROOT / run["command"][1]).exists())

    def test_missing_guest_frame_fails(self):
        with self.assertRaises(ValueError):
            measure(ROOT, "sigma", self.setup.replace("1 VFRAMES", "0 VFRAMES"), 0, 1)


if __name__ == "__main__":
    unittest.main()
