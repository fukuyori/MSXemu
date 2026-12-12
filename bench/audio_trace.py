"""Summarize audio-trace.fs logs; rates describe queues/engine, not speakers."""
import argparse
import json
import re
from pathlib import Path


def summarize(text):
    lines = text.splitlines()
    headers = [i for i, line in enumerate(lines) if line.startswith('frame host-us ')]
    if len(headers) != 1:
        raise ValueError('expected one trace header')
    start = headers[0]
    names = lines[start].split()
    rows = []
    for line in lines[start + 1:]:
        if line.startswith('Trace frames='):
            break
        values = line.split()
        if len(values) != len(names):
            raise ValueError('incomplete trace row')
        rows.append(dict(zip(names, map(int, values))))
    summary = re.search(r'Trace frames=\s*(\d+)\s+total-pcm=\s*(\d+)\s+'
                        r'gaps=\s*(\d+)\s+lost=\s*(\d+)\s+late=\s*(\d+)\s+paint=\s*(\d+)', text)
    if not summary or not re.search(r'<0>\s*$', text):
        raise ValueError('missing completion summary or empty final stack')
    frames, total, gaps, lost, late, paint = map(int, summary.groups())
    if len(rows) != frames + 1 or [r['frame'] for r in rows] != list(range(frames + 1)):
        raise ValueError('missing or repeated frames')
    if frames < 1:
        raise ValueError('trace has no frames')
    if [rows[-1][key] for key in ('total-pcm', 'gaps', 'lost', 'late')] != [total, gaps, lost, late]:
        raise ValueError('summary disagrees with final row')
    for previous, current in zip(rows, rows[1:]):
        if current['host-us'] <= previous['host-us']:
            raise ValueError('host clock did not advance')
        if any(current[key] < previous[key] for key in ('total-pcm', 'gaps', 'lost', 'late')):
            raise ValueError('counter reset in trace')
        if current['total-pcm'] - previous['total-pcm'] != current['pcm']:
            raise ValueError('PCM total disagrees with frame count')
    # Exclude initial PCM prefill and engine initialization from rate estimates.
    steady = [r for r in rows if r['host-us'] - rows[0]['host-us'] >= 1_000_000]
    rates = None
    if len(steady) >= 2:
        first, last = steady[0], steady[-1]
        seconds = (last['host-us'] - first['host-us']) / 1_000_000
        generated = last['total-pcm'] - first['total-pcm']
        # SOUND-SEND inserts 1600 silent frames on an empty queue. The initial
        # 2400-frame prefill cancels between the endpoints of this difference.
        accepted = generated - (last['lost'] - first['lost']) + 1600 * (last['gaps'] - first['gaps'])
        rates = {'seconds': seconds, 'generated_frames_per_second': generated / seconds,
                 'consumed_frames_per_second': (accepted - last['queued'] + first['queued']) / seconds}
        if first.get('engine-ms', -1) >= 0 and last.get('engine-ms', -1) >= first['engine-ms']:
            rates['engine_frames_per_second'] = (last['engine-ms'] - first['engine-ms']) * 48 / seconds
    events = []
    accepted_pcm = [b['pcm'] - (b['lost'] - a['lost']) for a, b in zip(rows, rows[1:])]
    for previous, current in zip(rows, rows[1:]):
        if current['lost'] > previous['lost'] or current['gaps'] > previous['gaps']:
            events.append({'frame': current['frame'], 'elapsed_us': current['host-us'] - rows[0]['host-us'],
                           'lost_delta': current['lost'] - previous['lost'],
                           'gaps_delta': current['gaps'] - previous['gaps'],
                           'pcm': current['pcm'], 'queued_before_write': current['prior-queued'],
                           'accepted_pcm': current['pcm'] - (current['lost'] - previous['lost']),
                           'queued_after_pacing': current['queued']})
    return {'frames': frames, 'total_pcm': total, 'accepted_pcm': total - lost,
            'accepted_pcm_per_frame_min': min(accepted_pcm),
            'accepted_pcm_per_frame_max': max(accepted_pcm),
            'accepted_pcm_source': 'generated minus production AUDIO-LOST delta; silent refills excluded',
            'gaps': gaps, 'lost': lost, 'late': late,
            'paint_failed': paint, 'queued_min': min(r['queued'] for r in rows),
            'queued_max': max(r['queued'] for r in rows),
            'queued_before_write_max': max(r['prior-queued'] for r in rows[1:]),
            'pcm_per_frame_min': min(r['pcm'] for r in rows[1:]),
            'pcm_per_frame_max': max(r['pcm'] for r in rows[1:]),
            'host_step_max_us': max(b['host-us'] - a['host-us'] for a, b in zip(rows, rows[1:])),
            'device_reported_all_rows': all(r['device'] != 0 for r in rows),
            'steady_rates': rates, 'events': events}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs', type=Path, nargs='+')
    args = parser.parse_args()
    results = {str(path): summarize(path.read_text(encoding='utf-8-sig')) for path in args.logs}
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
