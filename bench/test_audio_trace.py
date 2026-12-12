"""Accounting checks for the diagnostic log analyzer (no audio device required)."""
import unittest

from audio_trace import summarize


def trace(loss=0, gap=0, queued_step=0):
    lines = ['frame host-us cycles sample-at pcm total-pcm lost gaps queued prior-queued late cpu-us device engine-ms']
    for i in range(4):
        row = [i, i * 1_000_000, 0, 0, 48000 if i else 0, i * 48000,
               i * loss, i * gap, 2400 + i * queued_step, 1600, 0, 0, -1, i * 1000]
        lines.append(' '.join(map(str, row)))
    lines += [f'Trace frames=3 total-pcm=144000 gaps={gap * 3} lost={loss * 3} late=0 paint=0', '<0>']
    return '\n'.join(lines)


class Accounting(unittest.TestCase):
    def test_steady_clock(self):
        result = summarize(trace())
        self.assertEqual(result['steady_rates']['consumed_frames_per_second'], 48000)
        self.assertEqual(result['steady_rates']['engine_frames_per_second'], 48000)
        self.assertEqual(result['events'], [])

    def test_rejected_samples_reduce_consumption(self):
        result = summarize(trace(loss=12000))
        self.assertEqual(result['steady_rates']['generated_frames_per_second'], 48000)
        self.assertEqual(result['steady_rates']['consumed_frames_per_second'], 36000)
        self.assertEqual(result['events'][0]['frame'], 1)
        self.assertEqual(result['events'][0]['lost_delta'], 12000)
        self.assertEqual(result['accepted_pcm'], 108000)
        self.assertEqual(result['events'][0]['accepted_pcm'], 36000)

    def test_queue_growth_is_not_consumption(self):
        self.assertEqual(summarize(trace(queued_step=200))['steady_rates']['consumed_frames_per_second'], 47800)

    def test_silent_refill_counts_as_accepted_input(self):
        self.assertEqual(summarize(trace(gap=1))['steady_rates']['consumed_frames_per_second'], 49600)

    def test_incomplete_and_reset_logs_rejected(self):
        for text in [trace().replace('<0>', ''), trace().replace('Trace frames=3', 'Trace frames=4'),
                     trace().replace('96000 0 0', '47000 0 0')]:
            with self.assertRaises(ValueError):
                summarize(text)


if __name__ == '__main__':
    unittest.main()
