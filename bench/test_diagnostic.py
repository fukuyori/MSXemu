"""Diagnostic acceptance checks: truncation and errors must never pass."""
import unittest

from run_diagnostic import check_output


class Completion(unittest.TestCase):
    def test_replay_requires_requested_frames_and_empty_stack(self):
        text = 'Replay frames=60 guest-frame=240\n<0> '
        self.assertEqual(check_output('replay', text, 60)['guest_frame'], 240)
        for bad in (text.replace('60 ', '59 '), text.replace('<0>', '<1>'), ''):
            with self.assertRaises(ValueError):
                check_output('replay', bad, 60)

    def test_player_early_close_and_errors(self):
        text = 'Frames: 60 CPU cycles: 123 Audio gaps/lost: 0 0 Late frames: 0\nPaint wait failed: 0'
        check_output('player', text, 60)
        for bad in (text.replace('Frames: 60', 'Frames: 59'),
                    text.replace('gaps/lost: 0 0', 'gaps/lost: 0 1'),
                    text.replace('Late frames: 0', 'Late frames: 1'),
                    text.replace('failed: 0', 'failed: -1')):
            with self.assertRaises(ValueError):
                check_output('player', bad, 60)

    def test_cycles_requires_rows_and_all_requests(self):
        rows = '\n'.join(f'{i} {i} 0 0 0 0 0 0 {i}' for i in range(121))
        text = ('frame guest-frame cycles gaps lost late prior-queued queued host-us\n' + rows +
                '\nState cycles frames=120 saves=1 loads=1 gaps=0 lost=0 late=0 paint=0\n<0>')
        check_output('cycles', text, 120)
        for bad in (text.replace('saves=1', 'saves=0'), text.replace('loads=1', 'loads=0'),
                    text.replace('60 60 0 0 0 0 0 0 60\n', ''),
                    text.replace('60 60 0 0 0 0 0 0 60', '60 60 0 0 1 0 0 0 60')):
            with self.assertRaises(ValueError):
                check_output('cycles', bad, 120)


if __name__ == '__main__':
    unittest.main()
