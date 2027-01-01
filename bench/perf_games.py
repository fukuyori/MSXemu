"""Paired RGB benchmark on private game replays. MIT 2027 fukuyori."""
import argparse
from pathlib import Path

from game_replay import ROOT, workload
from perf_compare import run_case
from perf_evidence import start_hash
from perf_timing import measure

# Short scenes are replayed in several processes so that each sample covers
# more than four seconds. Every process restores the same starting MSS.
REPLAYS = {'b1': 3, 'b2': 2, 'b3': 2, 'c1': 3, 'c3': 1}


def prepared(scene):
    """Warm the same path, then restore before the synchronization barrier."""
    _, _, source, frames = workload(scene)
    return source + f': WARM {min(frames, 120)} 0 DO PERF-FRAME LOOP ; WARM RESTORE-SCENE\n'


def total(replays):
    def sample(*args):
        runs = [measure(*args) for _ in range(replays)]
        result = dict(elapsed_ns=sum(r['elapsed_ns'] for r in runs), runs=runs)
        if args[-1]:
            for key in ('frame_us', 'budget_us'):
                result[key] = [x for r in runs for x in r.pop(key)]
        return result
    return sample


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene', choices=REPLAYS)
    p.add_argument('--root-b', type=Path)
    p.add_argument('--baseline', type=Path)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if bool(a.root_b) != bool(a.baseline):
        p.error('provide --root-b and --baseline together')
    base, spec, _, frames = workload(a.scene)
    a.root_a, a.sigma, a.warmup, a.frames = ROOT, 'sigma', 0, frames
    source = prepared(a.scene)
    if a.root_b and len({start_hash(r, a.sigma, source, frames) for r in (ROOT, a.root_b)}) != 1:
        raise ValueError('final states differ')
    a.output.mkdir(parents=True)
    case = dict(rom=base + '/cart.rom', spec=spec, replays=REPLAYS[a.scene])
    run_case(a, a.scene, {a.scene: case}, prepared, total(REPLAYS[a.scene]))


if __name__ == '__main__':
    main()
