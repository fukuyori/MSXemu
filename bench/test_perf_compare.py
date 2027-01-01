"""Boundary and recovery checks for the serial benchmark runner."""
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import perf_compare as pc


def pairs(values):
    result = []
    for i, value in enumerate(values):
        order = 'AB' if i % 2 == 0 else 'BA'
        result.append({
            'normal': {x: {'elapsed_ns': 100 if x == 'A' else 100-value} for x in order},
            'detail': {x: {'frame_us': [10, 20], 'budget_us': [20, 20]} for x in order}})
    return result


class Gates(unittest.TestCase):
    def test_stability(self):
        self.assertTrue(pc.summarize(pairs([-2]*9+[30]))['stable'])
        self.assertFalse(pc.summarize(pairs([0]*8+[-3, 3]))['stable'])

    def test_adoption(self):
        ref = pc.summarize(pairs([0]*10))
        for xs, primary, secondary in [([5]*9+[0], True, True), ([5]*8+[0]*2, False, True),
                                       ([4]*10, False, True), ([-2]*10, False, True),
                                       ([-3]*10, False, False)]:
            r = pc.summarize(pairs(xs), ref)
            self.assertEqual((r['primary_ok'], r['secondary_ok']), (primary, secondary))

    def test_latency(self):
        self.assertEqual(pc.percentile(list(range(1, 101)), 99), 99)
        ref = pc.summarize(pairs([0]*10))
        rows = pairs([8]*10)
        for row in rows[:2]:
            row['detail']['B']['frame_us'][1] += 1
        result = pc.summarize(rows, ref)
        self.assertEqual(result['repeated_new_overruns'], [2])
        self.assertFalse(result['primary_ok'])
        for row in rows:
            row['detail']['B']['frame_us'][1] += 3
        self.assertEqual(pc.summarize(rows, ref)['delay_change']['overruns'], 1)

    def test_incomplete_or_reordered(self):
        with self.assertRaises(ValueError):
            pc.summarize(pairs([0]*9))
        with self.assertRaises(ValueError):
            pc.summarize(pairs([0]*10)[::-1])

    @patch('perf_compare.measure')
    def test_total(self, measure):
        measure.side_effect = lambda *args: {'elapsed_ns': 10, 'frame_us': [1, 2], 'budget_us': [3, 3]}
        detail = pc.total(3)('root', 'sigma', '', 0, 2, True)
        self.assertEqual((measure.call_count, detail['elapsed_ns'], len(detail['runs'])), (3, 30, 3))
        self.assertEqual((detail['frame_us'], detail['budget_us']), ([1, 2]*3, [3]*6))
        self.assertNotIn('frame_us', pc.total(2)('root', 'sigma', '', 0, 2, False))

    @patch('perf_compare.environment', return_value={})
    @patch('perf_compare.start_hash', return_value='same')
    @patch('perf_compare.snapshot', return_value={'files': {}})
    @patch('perf_compare.measure')
    def test_retry(self, measure, *_):
        sample = {'elapsed_ns': 10, 'frame_us': [10], 'budget_us': [20]}
        measure.side_effect = [sample, ValueError('clock')] + [sample]*40
        with tempfile.TemporaryDirectory() as d:
            args = SimpleNamespace(output=Path(d), root_a=Path(d), root_b=None,
                                   baseline=None, sigma='sigma', warmup=0, frames=1)
            with patch('builtins.print'):
                pc.run_case(args, 'msx1-demo')
            report = json.loads((Path(d)/'msx1-demo.json').read_text())
            self.assertEqual(report['status'], 'complete')
            self.assertEqual(report['failures'][0]['reason'], 'clock')
            self.assertEqual(len(report['pairs']), 10)


if __name__ == '__main__':
    unittest.main()
