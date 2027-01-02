"""Partial scrolling inputs and functional RGB comparisons. MIT 2026 fukuyori."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from perf_inputs import setup
from perf_oracle import ROOT, compare
from rgb_trial import revert

SIGMA = os.environ.get('SIGMA', 'sigma')
SCROLL = """
128 9 V2-REG! V2-TIMING-RESET
: INIT-ROWS 212 0 DO VRAM I 128 * + 128 I 12 MOD 1+ 17 * FILL LOOP ;
INIT-ROWS
: FIXED-ROWS VFRAMES @ 24 MOD 8 16 WITHIN IF 8 ELSE 64 THEN ;
: SCROLL-PART { top | start -- }
 VRAM top 128 * + TO start
 start 128 + start 211 top - 128 * MOVE
 VRAM 211 128 * + 128 VFRAMES @ 212 + 12 MOD 1+ 17 * FILL ;
"""
EDGES = """
0 8 V2-REG! 252 5 V2-REG! 16 6 V2-REG!
60 VRAM SPR2-ATTR + C! 4 VRAM SPR2-ATTR + 1+ C!
0 VRAM SPR2-ATTR + 2 + C! 216 VRAM SPR2-ATTR + 4 + C!
VRAM SPR2-ATTR + 512 - 8 15 FILL VRAM SPR-PAT-BASE + 8 255 FILL
: PERF-FRAME
 0 PCM# ! 64 SCROLL-PART
 MACHINE @ 2 = IF VFRAMES @ 4 AND IF 2 ELSE 0 THEN 25 V2-REG! THEN
 BEGIN VLINE @ 64 < WHILE VSTART @ LINE-TICKS + RUN CYCLES @ DEVICES-TO REPEAT
 15 16 V2-REG! VFRAMES @ 2 AND IF 112 ELSE 7 THEN V2-PALETTE! 0 V2-PALETTE!
 BEGIN VLINE @ WHILE VSTART @ LINE-TICKS + RUN CYCLES @ DEVICES-TO REPEAT ;
"""
BASIC = ': PERF-FRAME FIXED-ROWS SCROLL-PART RUN-FRAME ;\n'


def partial(machine, edges=False):
    if machine not in ('msx2', 'msx2plus'):
        raise ValueError(machine)
    prefix, marker, _ = setup(machine + '-static').partition(': PERF-FRAME')
    if not marker:
        raise ValueError('missing input driver')
    return prefix + SCROLL + (EDGES if edges else BASIC)


def inject(root, before, after):
    path = root / 'src/v9958.fs'
    s = path.read_text(encoding='utf8')
    if s.count(before) != 1:
        raise ValueError(before)
    path.write_text(s.replace(before, after), encoding='utf8')


def inspect(root, source):
    path = root / 'observe.fs'
    path.write_text(source + '\n.S BYE\n', encoding='utf8')
    r = subprocess.run([SIGMA, path.name], cwd=root, capture_output=True, timeout=90)
    if r.returncode or not r.stdout.strip().endswith(b'<0>'):
        raise ValueError(r.stdout + r.stderr)
    return list(map(int, r.stdout.strip()[:-3].split()))


def copies(folder, roms, extra=()):
    """Copy the product twice. `plain` converts every row, `reuse` can be instrumented."""
    plain, reuse = Path(folder) / 'plain', Path(folder) / 'reuse'
    for root in (plain, reuse):
        for name in ('src', 'vendor', 'firmware', *extra):
            shutil.copytree(ROOT / name, root / name)
        (root / 'build/fixtures').mkdir(parents=True, exist_ok=True)
        for rom in roms:
            shutil.copyfile(ROOT / rom, root / rom)
    revert(plain)
    return plain, reuse


def main():
    (ROOT / 'build').mkdir(exist_ok=True)
    machines = ('msx2', 'msx2plus')
    with tempfile.TemporaryDirectory(dir=ROOT / 'build') as tmp:
        plain, root = copies(tmp, [Path('build/fixtures') / (m + '-demo.rom') for m in machines])
        for machine in machines:
            for edges in (False, True):
                source = partial(machine, edges)
                report = compare(plain, root, SIGMA, source, 48, 11)
                if report['pcm_bytes'] != 76900:
                    raise ValueError('expected 48 complete NTSC audio frames')
                print(machine, edges, json.dumps(report), flush=True)
        # Count decisions in a separate copy after the uninstrumented comparisons.
        inject(root, ': RC-SAMPLE', 'VARIABLE T-HIT VARIABLE T-SKIP VARIABLE T-STOP\n: RC-SAMPLE')
        inject(root, '1696 RC-SKIP !', '1696 RC-SKIP ! 1 T-STOP +!')
        inject(root, '-1 RC-SKIP +!', '-1 RC-SKIP +! 1 T-SKIP +!')
        inject(root, '1 RC-HITS +!', '1 RC-HITS +! 1 T-HIT +!')
        for machine in ('msx2', 'msx2plus'):
            values = inspect(root, partial(machine) + """
CREATE LAST-ROWS 108544 ALLOT
: UNCHANGED { | n -- count }
 212 0 DO PICTURE I 512 * + 512 LAST-ROWS I 512 * + 512 COMPARE 0= IF 1 +TO n THEN LOOP
 PICTURE LAST-ROWS 108544 MOVE n ;
: OBSERVE LAST-ROWS 108544 ERASE 48 0 DO
 0 T-HIT ! 0 T-SKIP ! PERF-FRAME T-HIT @ . T-SKIP @ . RC-SKIP @ . UNCHANGED . CR
 LOOP T-STOP @ . ;
OBSERVE
""")
            rows = list(zip(*[iter(values[:-1])] * 4, strict=True))
            if len(rows) != 48 or values[-1] != 2:
                raise ValueError('expected two pauses in 48 frames')
            for i, row in enumerate(rows):
                phase = i % 24
                same = 0 if i == 0 else (8 if 8 <= phase < 16 else 64)
                skip = 212 if 10 <= phase < 18 else 0
                remaining = 212 * (17 - phase) if 9 <= phase < 18 else 0
                hits = 0 if skip else (8 if phase == 18 else same)
                if row != (hits, skip, remaining, same):
                    raise ValueError((machine, i + 1, row))
            print(machine, dict(zip(('hits', 'skipped', 'unchanged'),
                                     (sum(r[j] for r in rows) for j in (0, 1, 3)))))
            pixels = inspect(root, partial(machine, True) + """
: SAMPLE-EDGE 12 0 DO PERF-FRAME
 PICTURE 63 512 * + 8 + C@ . PICTURE 64 512 * + 16 + C@ .
 RGB-PICTURE 63 2048 * + 64 + L@ . RGB-PICTURE 64 2048 * + 64 + L@ . CR
 LOOP ;
SAMPLE-EDGE
""")
            previous = 0xffffff
            for i in range(12):
                index = 0 if machine == 'msx2plus' and i & 4 else 15
                color = 0xff0000 if i & 2 else 0xff
                if pixels[4*i:4*i+4] != [index, 15, previous, color]:
                    raise ValueError((machine, i + 1, pixels[4*i:4*i+4]))
                previous = color
            print(machine, 'sprite, palette and mask checks passed', flush=True)


if __name__ == '__main__':
    main()
