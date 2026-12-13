"""R28: four sequential ten-minute native PCM trials, including active FM.

Self-authored ROM; no OS input injection. MIT copyright 2026 fukuyori.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import subprocess
import time
from music_probe import generate

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sigma', default=r'C:\Program Files\FORTH Sigma\sigma.exe')
    parser.add_argument('--seconds', type=int, default=600, help='600 for R28; shorter durations are preflight only')
    args = parser.parse_args()
    if args.seconds <= 0:
        raise ValueError('Seconds must be positive')
    out = args.output.resolve()
    if not out.is_relative_to(ROOT):
        raise ValueError('Output must be inside the checkout')
    out.mkdir(parents=True, exist_ok=False)
    files = [ROOT/'play.fs', ROOT/'bench/state-cycles.fs', Path(__file__),
             ROOT/'bench/music_probe.py', *sorted((ROOT/'src').glob('*.fs')),
             *sorted((ROOT/'vendor/forth-sigma').glob('*.fs'))]

    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def hashes():
        return {p.relative_to(ROOT).as_posix(): sha(p) for p in files}

    before = hashes()
    report = dict(base_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                  platform=platform.platform(), processor=platform.processor(), sources=before,
                  logical_input_only=True, sequential=True, seconds_requested=args.seconds, trials=[])

    def run(command, name, timeout):
        start = time.perf_counter()
        p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=timeout)
        text = p.stdout+p.stderr
        (out/(name+'.log')).write_text(text, encoding='utf-8')
        if p.returncode:
            raise RuntimeError(name+': '+text[-1000:])
        return text, time.perf_counter()-start

    try:
        for machine, label in [(1, 'msx2'), (2, 'msx2+')]:
            stem = 'msx2' if machine == 1 else 'msx2plus'
            probe = out/(stem+'-probe')
            generate(probe, machine=machine, sustain=True, video=True, psg=True)
            prefix = (probe/'probe.fs').read_text(encoding='utf-8').split('S" '+probe.as_posix()+'/pcm.bin"', 1)[0]
            base = out/(stem+'-base.mss')
            prep = out/(stem+'-prepare.fs')
            prep.write_text(prefix+f': WARMUP 45 0 DO RUN-FRAME LOOP ; WARMUP\nS" {base.as_posix()}" MSX-SAVE\n.\" PREPARED\" CR .S BYE\n', encoding='utf-8')
            text, _ = run([args.sigma, str(prep)], stem+'-prepare', 60)
            if 'PREPARED' not in text or '<0>' not in text:
                raise AssertionError(text)
            for cycles in [False, True]:
                name = stem+('-cycles' if cycles else '-normal')
                frames = math.ceil(args.seconds*3579545/59736)
                if cycles:
                    frames = math.ceil(frames/120)*120
                    if frames > 36000:
                        raise ValueError('State-cycle harness supports at most 36000 frames')
                command = [args.sigma, 'bench/state-cycles.fs' if cycles else 'play.fs',
                           '--machine', label, '--mapper', 'normal', '--cart', str(probe/'probe.rom'),
                           '--load-state', str(base), '--state', str(out/(name+'-quick.mss')),
                           '--frames', str(frames), '--save-on-exit', str(out/(name+'-end.mss'))]
                cart_before, base_before = sha(probe/'probe.rom'), sha(base)
                print('START', name, frames, 'frames', flush=True)
                text, elapsed = run(command, name, 1500)
                pauses = [(int(us), int(error)) for us, error in re.findall(r'STATE-PAUSE us=(\d+) error=(-?\d+)', text)]
                if cycles:
                    m = re.search(r'State cycles frames=\s*(\d+) saves=\s*(\d+) loads=\s*(\d+) gaps=\s*(\d+) lost=\s*(\d+) late=\s*(\d+) paint=\s*(\d+)', text)
                    healthy = bool(m and list(map(int, m.groups())) == [frames, frames//120, frames//120, 0, 0, 0, 0]
                                   and len(pauses) == frames//60 and all(error == 0 for _, error in pauses))
                else:
                    m = re.search(r'Frames:\s*(\d+) CPU cycles:\s*(\d+) Audio gaps/lost:\s*(\d+)\s+(\d+) Late frames:\s*(\d+)', text)
                    paint = re.search(r'Paint wait failed:\s*(\d+)', text)
                    healthy = bool(m and paint and int(m[1]) == frames and all(int(m[i]) == 0 for i in [3, 4, 5]) and int(paint[1]) == 0)
                inputs_unchanged = cart_before == sha(probe/'probe.rom') and base_before == sha(base)
                healthy = healthy and inputs_unchanged
                frame_rows = [list(map(int, line.split())) for line in text.splitlines()
                              if re.fullmatch(r'(?:-?\d+\s+){8}-?\d+\s*', line)] if cycles else []
                report['trials'].append(dict(name=name, command=command, frames=frames,
                    nominal_frame_seconds=frames*59736/3579545, elapsed_seconds=elapsed,
                    healthy=healthy, metrics=list(map(int, m.groups())) if m else None,
                    pauses=[dict(us=us, error=error) for us, error in pauses],
                    maximum_pause_us=max((us for us, _ in pauses), default=0),
                    last_frame_row=frame_rows[-1] if frame_rows else None,
                    inputs_unchanged=inputs_unchanged,
                    cart_sha256=cart_before, base_sha256=base_before, end_sha256=sha(out/(name+'-end.mss'))))
                print('FINISHED', name, 'healthy=', healthy, 'seconds=', round(elapsed, 3), flush=True)
                if not healthy:
                    raise AssertionError(name+' diagnostics failed')
    finally:
        report['sources_unchanged'] = before == hashes()
        report['passed'] = len(report['trials']) == 4 and all(t['healthy'] for t in report['trials']) and report['sources_unchanged']
        (out/'results.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    if not report['passed']:
        raise AssertionError('Soak incomplete or source changed')


if __name__ == '__main__':
    main()
