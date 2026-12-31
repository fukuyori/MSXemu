"""Feature tests for frame comparisons. MIT copyright 2026 fukuyori."""
import io
import os
import struct
import unittest
from unittest.mock import patch

import perf_oracle as oracle
from perf_inputs import setup


class FrameRecords(unittest.TestCase):
    def test_malformed_or_incomplete_packets(self):
        prefix = struct.pack('<Qh', 1, 7)
        header = struct.pack('<8sI52x', b'SIGMSX01', 100)
        for data in (b'', bytes(8), struct.pack('<Q', 2049), prefix[:-1],
                     prefix + bytes(64), prefix + header + bytes(35)):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                oracle._frame(io.BytesIO(data), 'frame 1')

    def test_mss_offset_reports_payload_before_checksum(self):
        left = bytes(100)
        right = bytearray(left)
        right[32] = 42
        right[99] = 2
        with self.assertRaisesRegex(AssertionError, 'byte 99'):
            oracle._same(left, right, 'MSS', mss=True)
        right[99] = 0
        with self.assertRaisesRegex(AssertionError, 'byte 32'):
            oracle._same(left, right, 'MSS', mss=True)

    def test_pcm_length_difference(self):
        with self.assertRaisesRegex(AssertionError, 'byte 2, expected EOF'):
            oracle._same(bytes(2), bytes(4), 'PCM')

    def test_invalid_checkpoint(self):
        for split in (0, 4, 5):
            with self.assertRaises(ValueError):
                oracle.compare('.', '.', 'sigma', '', frames=4, split=split)


class SigmaRuns(unittest.TestCase):
    def compare(self, case):
        return oracle.compare(oracle.ROOT, oracle.ROOT, os.getenv('SIGMA', 'sigma'),
                              setup(case), frames=4, split=2)

    def test_continuous_and_restored(self):
        for case in ('msx1-demo', 'msx2-static', 'msx2plus-change'):
            with self.subTest(case=case):
                result = self.compare(case)
                self.assertEqual(result['runs'], ['A', 'B', 'A-to-B', 'B-to-A'])
                self.assertGreater(result['pcm_bytes'], 0)

    def test_injected_defects(self):
        original = oracle._program
        for run, change, expected in (
            ('B', 'PCM C@ 1 XOR PCM C!', 'frame 1 B PCM: byte 0'),
            ('A-to-B', 'RGB-PICTURE C@ 1 XOR RGB-PICTURE C!', 'frame 3 A-to-B MSS: byte'),
            ('B-to-A', '1 CYCLES +!', 'frame 3 B-to-A MSS: byte'),
        ):
            def altered(source, frames, checkpoint, end, split):
                if end.name == f'{run}-end.mss':
                    source += f'\n: ORACLE-FAULT PERF-FRAME {change} ;\n'
                program = original(source, frames, checkpoint, end, split)
                if end.name == f'{run}-end.mss':
                    return program.replace('>R PERF-FRAME R>', '>R ORACLE-FAULT R>')
                return program

            with self.subTest(run=run), patch.object(oracle, '_program', altered):
                with self.assertRaisesRegex(AssertionError, expected):
                    self.compare('msx2-static')


if __name__ == '__main__':
    unittest.main()
