"""Observe AY step constraints in a temporary instrumented build. MIT 2026 fukuyori."""
import json

from perf_inputs import CASES, setup
from rgb_probe import execute, inject

# Count ties independently and check every reconstructed bound against the real word.
HOOK = """
CREATE LIMITS 9 CELLS ALLOT
: LIMIT+ ( index -- ) CELLS LIMITS + 1 SWAP +! ;
: OBSERVE { steps | n tone noise env single period -- n }
 steps ZX-STEP-LIMIT TO n
 steps 1+ TO tone steps 1+ TO env
 3 0 DO
   I ZX-TONE-PERIOD TO period
   period 1 = IF TRUE TO single
   ELSE period ZX-TONE-COUNT I CELLS + @ - 1 MAX tone MIN TO tone THEN
 LOOP
 ZX-NOISE-PERIOD ZX-NOISE-COUNT @ - 1 MAX 2 * 1 - ZX-NOISE-HALF @ + TO noise
 ZX-ENV-HOLDING @ 0= IF ZX-ENV-PERIOD ZX-ENV-COUNT @ - 1 MAX TO env THEN
 steps tone MIN noise MIN env MIN single IF DROP 1 THEN n <> IF -24 THROW THEN
 0 LIMIT+ n LIMITS CELL+ +!
 n 1 = IF 2 LIMIT+ THEN
 n steps = IF 3 LIMIT+ THEN
 n tone = IF 4 LIMIT+ THEN
 n noise = IF 5 LIMIT+ THEN
 n env = IF 6 LIMIT+ THEN
 single IF 7 LIMIT+ steps tone MIN noise MIN env MIN 1 > IF 8 LIMIT+ THEN THEN
 n ;
"""
REPORT = """
: OBSERVE-FRAMES 120 0 DO PERF-FRAME LOOP ;
: REPORT-LIMITS 9 0 DO LIMITS I CELLS + @ . LOOP CR ;
OBSERVE-FRAMES LIMITS 9 CELLS ERASE OBSERVE-FRAMES REPORT-LIMITS
"""
KEYS = 'calls steps one_step requested tone_gt1 noise envelope period_one exclusive_one'.split()


def run(case):
    source = inject(setup(case), 'src/msx.fs', 'INCLUDE vendor/forth-sigma/ay.fs',
                    'INCLUDE vendor/forth-sigma/ay.fs')
    source = inject(source, 'vendor/forth-sigma/ay.fs', ': ZX-FAST-STEPS ',
                    HOOK + '\n: ZX-FAST-STEPS ')
    old = 'steps ZX-STEP-LIMIT TO n n ZX-ADVANCE-STEPS'
    if source.count(old) != 1:
        raise ValueError('check ZX-FAST-STEPS call site')
    counts = execute(source.replace(old, 'steps OBSERVE TO n n ZX-ADVANCE-STEPS') + REPORT)
    report = dict(zip(KEYS, counts, strict=True))
    if not 0 <= report['exclusive_one'] <= report['period_one'] <= report['one_step'] <= report['calls'] <= report['steps']:
        raise ValueError('inconsistent step counters')
    if not report['calls']:
        raise ValueError('no calls observed')
    return report


if __name__ == '__main__':
    for name in CASES:
        print(json.dumps({name: run(name)}), flush=True)
