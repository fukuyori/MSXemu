"""Full-screen scrolling and RGB recovery checks without timing. MIT 2027 fukuyori."""
import shutil
import tempfile
from pathlib import Path

from perf_inputs import setup
from perf_oracle import ROOT, compare
from rgb_partial import SIGMA, inject, inspect
from rgb_trial import apply

MODES = {'msx2': ('g4', 'g7'), 'msx2plus': ('g4', 'g7', 'yjk', 'yae')}
FRAMES = 48


def full(machine, mode, recovery, split=False):
    """Scroll one line per frame, optionally stopping for ten frames in every 24.

    With split, toggle R#1 sprite size at lines 0 and 106 as split-screen games do.
    """
    if mode not in MODES[machine]:
        raise ValueError((machine, mode))
    prefix, marker, _ = setup(machine + '-static').partition(': PERF-FRAME')
    if not marker:
        raise ValueError('missing input driver')
    # The two halves of a YAE row select palette and direct colour respectively.
    rows = ('VRAM I 128 * + 128 I 12 MOD 2 + 17 * FILL' if mode == 'g4' else
            'VRAM I 256 * + DUP 128 I 12 MOD 2 + 16 * 8 + FILL '
            '128 + 128 I 12 MOD 2 + 16 * FILL')
    shift = '23 VR@ 1+ 255 AND 23 V2-REG!'
    if recovery:
        shift = f'VFRAMES @ 24 MOD 14 < IF {shift} THEN'
    r25 = {'yjk': 8, 'yae': 24}.get(mode, 0)
    frame = 'RUN-FRAME'
    if split:
        frame = """0 PCM# ! 66 1 V2-REG!
 BEGIN VLINE @ 106 < WHILE VSTART @ LINE-TICKS + RUN CYCLES @ DEVICES-TO REPEAT
 64 1 V2-REG!
 BEGIN VLINE @ WHILE VSTART @ LINE-TICKS + RUN CYCLES @ DEVICES-TO REPEAT"""
    return prefix + f"""
{6 if mode == 'g4' else 14} 0 V2-REG! 31 2 V2-REG!
128 9 V2-REG! V2-TIMING-RESET
{f'{r25} 25 V2-REG!' if machine == 'msx2plus' else ''}
: INIT-FULL 256 0 DO {rows} LOOP ;
INIT-FULL
: PERF-FRAME {shift} {frame} ;
"""


OBSERVE = f"""
CREATE PREV-RGB 434176 ALLOT
: SAME-RGB {{ | n -- count }}
 212 0 DO RGB-PICTURE I 2048 * + 2048 PREV-RGB I 2048 * + 2048 COMPARE
 0= IF 1 +TO n THEN LOOP RGB-PICTURE PREV-RGB 434176 MOVE n ;
: OBSERVE PREV-RGB 434176 ERASE
 {FRAMES} 0 DO
  0 T-SAVE ! 0 T-SKIP ! 0 T-HIT !
  PERF-FRAME V2-MODE . 25 VR@ . T-SAVE @ . T-SKIP @ . T-HIT @ . RC-SKIP @ . SAME-RGB . CR
 LOOP ;
OBSERVE
"""


def check_rows(root, machine, mode, recovery, split):
    values = inspect(root, full(machine, mode, recovery, split) + OBSERVE)
    rows = list(zip(*[iter(values)] * 7, strict=True))
    if len(rows) != FRAMES:
        raise ValueError('incomplete frame log')
    for frame, actual in enumerate(rows, 1):
        phase = (frame - 1) % 24 + 1 if recovery else frame
        same = 212 if recovery and phase > 14 else 0
        saved = skipped = hits = remaining = 0
        if mode in ('g4', 'g7'):
            # Two evaluation frames, eight paused. After stopping, frame 21
            # refreshes the stale cache before the first hit on frame 22.
            if split:
                # Every frame drops the history, so only the pause repeats.
                pos = (frame - 1) % 10 + 1
            else:
                pos = (phase - 1) % 10 + 1
            if recovery and phase > 21 and not split:
                hits = 212
            else:
                saved = 212 if pos <= 2 else 0
                skipped = 212 - saved
                remaining = 212 * (10 - pos) if pos >= 2 else 0
        expected = (12 if mode == 'g4' else 28, {'yjk': 8, 'yae': 24}.get(mode, 0),
                    saved, skipped, hits, remaining, same)
        if actual != expected:
            raise ValueError((machine, mode, recovery, split, frame, actual, expected))
    print(machine, mode, 'recovery' if recovery else 'scroll', 'split' if split else '',
          'saved/skipped/hits/same RGB', [sum(r[i] for r in rows) for i in (2, 3, 4, 6)])


def main():
    with tempfile.TemporaryDirectory(dir=ROOT / 'build') as tmp:
        root = Path(tmp)
        for name in ('src', 'vendor', 'firmware'):
            shutil.copytree(ROOT / name, root / name)
        (root / 'build/fixtures').mkdir(parents=True)
        apply(root)
        for machine in MODES:
            rom = Path('build/fixtures') / (machine + '-demo.rom')
            shutil.copyfile(ROOT / rom, root / rom)
        cases = [(m, mode, recovery, False) for m in MODES for mode in MODES[m]
                 for recovery in (False, True)]
        cases += [(m, 'g4', recovery, True) for m in MODES for recovery in (False, True)]
        for case in cases:
            report = compare(ROOT, root, SIGMA, full(*case), FRAMES, 16)
            if report['pcm_bytes'] != 76900:
                raise ValueError(report)
            print(*case, report['end_mss_sha256'], flush=True)

        # Only instrument the disposable copy after all byte comparisons.
        inject(root, ': RC-SAMPLE', 'VARIABLE T-SAVE VARIABLE T-SKIP VARIABLE T-HIT\n: RC-SAMPLE')
        inject(root, 'row old 512 MOVE', '1 T-SAVE +! row old 512 MOVE')
        inject(root, '-1 RC-SKIP +!', '1 T-SKIP +! -1 RC-SKIP +!')
        inject(root, '1 RC-HITS +!', '1 T-HIT +! 1 RC-HITS +!')
        for case in cases:
            check_rows(root, *case)


if __name__ == '__main__':
    main()
