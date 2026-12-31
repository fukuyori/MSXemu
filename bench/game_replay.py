"""Run a private MSX replay from a fixed MSS. MIT 2026 fukuyori."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

from perf_compare import affinity, delays
from perf_evidence import environment, snapshot, start_hash
from perf_timing import measure
from rgb_probe import execute, inject, HOOK as RGB_HOOK
from psg_probe import HOOK as AY_HOOK, KEYS

ROOT = Path(__file__).resolve().parents[1]
MACHINES = ('msx1', 'msx2', 'msx2+')
MAPPERS = ('normal', 'ascii8', 'ascii16', 'konami')


def number(n, end=255):
    if type(n) is not int or not 0 <= n <= end:
        raise ValueError('bad input value')
    return n


def workload(scene):
    if not scene.isascii() or not scene.replace('-', '').isalnum():
        raise ValueError('use a short ASCII scene identifier')
    base = 'build/scenes/' + scene
    spec = json.loads((ROOT/base/'input.json').read_text(encoding='utf-8-sig'))
    machine = MACHINES.index(spec['machine'])
    mapper = MAPPERS.index(spec['mapper'])
    region = ('international', 'jp').index(spec['region'])
    setup = f'''INCLUDE src/msx.fs
ALSO Z80 ALSO MSX DEFINITIONS DECIMAL
{machine} MACHINE ! {region} REGION ! LOAD-CBIOS
{mapper} MAPPER ! FALSE MAPPER-AUTO ! S" {base}/cart.rom" LOAD-CART MSX-RESET
: RESTORE-SCENE S" {base}/start.mss" MSX-LOAD ;
RESTORE-SCENE VFRAMES @ CONSTANT FIRST-FRAME
: FRAME-INPUT ( -- )
 KEYROWS 16 255 FILL JOYS 2 255 FILL
 VFRAMES @ FIRST-FRAME -
'''
    frames = 0
    for event in spec['events']:
        if set(event) - {'frames', 'keys', 'joy1', 'joy2'} or not number(event['frames'], 36000):
            raise ValueError('bad event')
        frames += event['frames']
        setup += f' DUP {frames} < IF DROP\n'
        for row, value in event.get('keys', {}).items():
            setup += f' {number(value)} KEYROWS {number(int(row), 15)} + C!\n'
        for i in range(2):
            setup += f' {number(event.get("joy"+str(i+1), 255))} JOYS {i} + C!\n'
        setup += ' EXIT THEN\n'
    if not 1 <= frames <= 36000:
        raise ValueError('bad interval')
    setup += ' -24 THROW ;\n: PERF-FRAME FRAME-INPUT RUN-FRAME ;\n'
    return base, spec, setup, frames


def observe(source, frames, upper):
    """Count events separately from timing. Inspect the pre-optimization version."""
    source = inject(source, 'src/msx.fs', 'INCLUDE vendor/forth-sigma/ay.fs',
                    'VARIABLE WRITES VARIABLE FM-CALLS VARIABLE YJK-LINES VARIABLE FM-ACTIVE\n'
                    'VARIABLE PAL-GEN INCLUDE vendor/forth-sigma/ay.fs')
    source = inject(source, 'vendor/forth-sigma/ay.fs', ': ZX-FAST-STEPS ',
                    AY_HOOK + '\n: ZX-FAST-STEPS ')
    old = 'steps ZX-STEP-LIMIT TO n n ZX-ADVANCE-STEPS'
    if source.count(old) != 1:
        raise ValueError('check AY instrumentation')
    source = source.replace(old, 'steps OBSERVE TO n n ZX-ADVANCE-STEPS')
    source = inject(source, 'src/machine.fs', 'value PSG-WRITE', '1 WRITES +! value PSG-WRITE')
    source = source.replace('value MUSIC-ADDR @ OPLL-WRITE', '1 FM-CALLS +! value MUSIC-ADDR @ OPLL-WRITE')
    source = inject(source, 'src/v9938.fs', 'V2-RGB i CELLS + ! ;',
                    'V2-RGB i CELLS + 2DUP @ <> IF 1 PAL-GEN +! THEN ! ;')
    source = inject(source, 'src/v9958.fs', ': INDEX-RGB {', ': RAW-RGB {')
    source = source.replace(': RGB-RESTORE (', RGB_HOOK + '\n: RGB-RESTORE (')
    source = source.replace('vy rgb YJK-SCROLL', '1 YJK-LINES +! vy rgb YJK-SCROLL')
    report = f'''
: OBSERVE-SCENE
 LIMITS 9 CELLS ERASE 0 WRITES ! 0 FM-CALLS ! 0 FM-ACTIVE !
 0 YJK-LINES ! 0 HIT# ! 0 ROW# !
 FRAME-LINES .
 {frames} 0 DO PERF-FRAME MUSIC-LAST @ IF 1 FM-ACTIVE +! THEN LOOP
 FRAME-LINES . WRITES @ . FM-CALLS @ . FM-ACTIVE @ .
 YJK-LINES @ . ROW# @ . HIT# @ .
 9 0 DO LIMITS I CELLS + @ . LOOP ;
OBSERVE-SCENE CR
'''
    names = 'lines_start lines_end psg_writes fm_writes fm_nonzero_at_frame_end yjk_lines indexed hits'.split()
    result = dict(zip(names + KEYS, execute(source+report), strict=True))
    if upper and not result['indexed'] + result['yjk_lines']:
        raise ValueError('no display lines')
    return result


def run(scene, mode, count):
    base, spec, source, frames = workload(scene)
    data = dict(scene=scene, frames=frames, spec=spec, environment=environment('sigma'),
                affinity=affinity(), mode=mode)
    def fingerprint():
        result = snapshot(ROOT, 'sigma', base+'/cart.rom', source)
        for name in (base+'/start.mss', base+'/input.json', 'bench/game_replay.py'):
            result['files'][name] = hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        return result

    data['before'] = fingerprint()
    data['initial'] = start_hash(ROOT, 'sigma', source, 0)
    data['final'] = start_hash(ROOT, 'sigma', source, frames)
    if mode == 'check':
        if data['final'] != start_hash(ROOT, 'sigma', source, frames):
            raise ValueError('replay changed')
    elif mode == 'observe':
        data['events'] = observe(source, frames, spec['machine'] != 'msx1')
    else:
        # Warm the same path, then restore before the synchronization barrier.
        warm = min(frames, 120)
        prepared = source + f': WARM {warm} 0 DO PERF-FRAME LOOP ; WARM RESTORE-SCENE\n'
        if start_hash(ROOT, 'sigma', prepared, frames) != data['final']:
            raise ValueError('warmup changed replay')
        data['normal'], data['detail'] = [], []
        for i in range(count):
            for detail in (False, True):
                sample = measure(ROOT, 'sigma', prepared, 0, frames, detail)
                if detail:
                    sample.update(delays(sample))
                data['detail' if detail else 'normal'].append(sample)
        data['warm_frames'] = warm
        data['median_ms'] = median(r['elapsed_ns'] for r in data['normal'])/1e6
    if data['before'] != fingerprint():
        raise ValueError('inputs changed')
    return data


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('check', 'observe', 'time'))
    p.add_argument('scenes', nargs='+')
    p.add_argument('--count', type=int, default=10)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    if a.count < 1:
        p.error('count must be positive')
    a.out.mkdir(parents=True)
    for name in a.scenes:
        d = run(name, a.mode, a.count)
        with (a.out/(name+'.json')).open('x', encoding='utf8') as file:
            json.dump(d, file)
        print(name, d['frames'], d['final'], d.get('events', d.get('median_ms')), flush=True)
