"""Gates and ordering of the rotating benchmark. MIT 2027 fukuyori."""
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import perf_round as pr


def rounds(base2, candidate):
    return [{'A': {'elapsed_ns': 100}, 'A2': {'elapsed_ns': 100 - a}, 'x': {'elapsed_ns': 100 - c}}
            for a, c in zip(base2, candidate, strict=True)]


def details(count=pr.DETAIL, **frames):
    row = {s: {'frame_us': list(frames.get(s, [10, 20])), 'budget_us': [20, 20]}
           for s in ('A', 'A2', 'x')}
    return [json.loads(json.dumps(row)) for _ in range(count)]


class Gates(unittest.TestCase):
    def test_order(self):
        sides = ['A', 'x', 'y', 'A2']
        seen = [pr.order(sides, i) for i in range(pr.ROUNDS + pr.DETAIL)]
        self.assertTrue(all(sorted(s) == sorted(sides) for s in seen))
        self.assertEqual({s[0] for s in seen[:4]}, set(sides))
        self.assertEqual(seen[4], sides[::-1])

    def test_stability(self):
        ok = pr.summarize(rounds([-2]*9 + [30], [0]*10), details(), ['x'])
        self.assertTrue(ok['stable'])
        bad = pr.summarize(rounds([0]*8 + [-3, 3], [9]*10), details(), ['x'])
        self.assertFalse(bad['stable'])
        self.assertFalse(bad['candidates']['x']['secondary_ok'])

    def test_adoption(self):
        for xs, primary, secondary in [([5]*9 + [0], True, True), ([5]*8 + [0]*2, False, True),
                                       ([4]*10, False, True), ([-2]*10, False, True),
                                       ([-3]*10, False, False)]:
            r = pr.summarize(rounds([0]*10, xs), details(), ['x'])['candidates']['x']
            self.assertEqual((r['primary_ok'], r['secondary_ok']), (primary, secondary))

    def test_latency(self):
        late = pr.summarize(rounds([0]*10, [8]*10), details(x=[10, 21]), ['x'])['candidates']['x']
        self.assertEqual(late['repeated_new_overruns'], [2])
        self.assertFalse(late['primary_ok'])
        wide = pr.summarize(rounds([0]*10, [8]*10), details(A2=[10, 25], x=[10, 19]), ['x'])
        self.assertEqual(wide['delay_width']['max_us'], 5)
        self.assertTrue(wide['candidates']['x']['primary_ok'])

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            pr.summarize(rounds([0]*9, [0]*9), details(), ['x'])
        with self.assertRaises(ValueError):
            pr.summarize(rounds([0]*10, [0]*10), details(1), ['x'])

    def test_time_limit(self):
        self.assertTrue(pr.affordable(0, None, None))
        self.assertTrue(pr.affordable(0, 180, None))
        self.assertFalse(pr.affordable(1, 180, None))
        self.assertTrue(pr.affordable(100, 180, 80))
        self.assertFalse(pr.affordable(100, 180, 81))

    def test_settled(self):
        def report(stable, status='complete'):
            return json.dumps({'case': 'c', 'status': status, 'summary': {'stable': stable}})
        with tempfile.TemporaryDirectory() as d:
            first, second = Path(d)/'one', Path(d)/'two'
            first.mkdir()
            second.mkdir()
            (first/'c-1.json').write_text(report(False))
            (first/'c-2.json').write_text(report(True, 'incomplete'))
            self.assertEqual(pr.settled([first]), {})
            (second/'c-1.json').write_text(report(True))
            self.assertEqual(pr.settled([first, second]), {'c': second/'c-1.json'})

    def test_plan(self):
        self.assertEqual(pr.plan('msx1-static', None)[2:4], (120, 600))
        self.assertEqual(pr.plan('msx2plus-change', None)[3], 300)
        self.assertEqual(pr.plan('msx1-zero', 50)[3], 50)

    @patch('perf_round.environment', return_value={})
    @patch('perf_round.start_hash', return_value='same')
    @patch('perf_round.snapshot', return_value={'files': {}})
    def test_retry(self, *_):
        sample = {'elapsed_ns': 10, 'frame_us': [10], 'budget_us': [20]}
        with tempfile.TemporaryDirectory() as d, patch('perf_round.measure') as measure:
            measure.side_effect = [sample, ValueError('clock')] + [sample]*60
            args = SimpleNamespace(sigma='sigma', frames=1)
            with patch('builtins.print'):
                summary = pr.attempt(args, 'msx1-static', {'x': Path(d)}, Path(d)/'out.json')
            report = json.loads((Path(d)/'out.json').read_text())
        self.assertTrue(summary['stable'])
        self.assertEqual(report['status'], 'complete')
        self.assertEqual(report['failures'][0]['reason'], 'clock')
        self.assertEqual((len(report['rounds']), len(report['details'])), (pr.ROUNDS, pr.DETAIL))


if __name__ == '__main__':
    unittest.main()
