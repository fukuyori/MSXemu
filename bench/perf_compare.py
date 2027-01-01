"""Sequential paired benchmark. MIT 2026 fukuyori."""
import argparse
import ctypes
import os
from collections import Counter
from datetime import datetime, timezone
import json
from math import ceil
from pathlib import Path
from statistics import median
import subprocess

from perf_evidence import environment, snapshot, start_hash
from perf_inputs import CASES, setup
from perf_timing import measure

ROOT = Path(__file__).resolve().parents[1]
METRICS = ('p99_us', 'max_us', 'overruns')


def affinity():
    if os.name != 'nt':
        return sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None
    process, system = ctypes.c_size_t(), ctypes.c_size_t()
    kernel = ctypes.windll.kernel32
    if not kernel.GetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.byref(process),
                                         ctypes.byref(system)):
        raise ctypes.WinError()
    return hex(process.value)


def percentile(data, percent):
    return sorted(data)[ceil(len(data) * percent / 100) - 1]


def delays(run):
    times = run['frame_us']
    late = [i for i, (value, budget) in enumerate(zip(times, run['budget_us'], strict=True), 1)
            if value > budget]
    return dict(p99_us=percentile(times, 99), max_us=max(times),
                overruns=len(late), late=late)


def summarize(pairs, baseline=None):
    if len(pairs) != 10:
        raise ValueError('ten complete pairs required')
    savings, new_late = [], Counter()
    changes = {k: [] for k in METRICS}
    for index, pair in enumerate(pairs):
        order = 'AB' if index % 2 == 0 else 'BA'
        if any(''.join(pair[key]) != order for key in ('normal', 'detail')):
            raise ValueError('unbalanced order')
        a, b = (pair['normal'][side]['elapsed_ns'] for side in 'AB')
        if min(a, b) <= 0:
            raise ValueError('invalid interval')
        savings.append(100 * (a - b) / a)
        if pair['detail']['A']['budget_us'] != pair['detail']['B']['budget_us']:
            raise ValueError('different frame budgets')
        da, db = (delays(pair['detail'][side]) for side in 'AB')
        new_late.update(set(db['late']) - set(da['late']))
        for key in METRICS:
            changes[key].append(db[key] - da[key])
    noise = percentile(list(map(abs, savings)), 90)
    limits = {k: percentile(list(map(abs, v)), 90) for k, v in changes.items()}
    result = dict(savings_pct=savings, median_pct=median(savings), wins=sum(x > 0 for x in savings),
                  absolute_p90_pct=noise, delay_absolute_p90=limits,
                  delay_change={k: median(v) for k, v in changes.items()},
                  repeated_new_overruns=sorted(i for i, n in new_late.items() if n >= 2))
    if baseline is None:
        result['stable'] = noise <= 2
    else:
        delay_ok = all(result['delay_change'][k] <= baseline['delay_absolute_p90'][k]
                       for k in METRICS) and not result['repeated_new_overruns']
        result['secondary_ok'] = baseline['stable'] and delay_ok and result['median_pct'] >= -2
        result['primary_ok'] = (result['secondary_ok'] and result['median_pct'] >= 5
                                and result['wins'] >= 9)
    return result


def write(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    tmp.replace(path)


def total(replays):
    """Sum several processes per sample to average differences between processes."""
    def sample(*args):
        runs = [measure(*args) for _ in range(replays)]
        result = dict(elapsed_ns=sum(r['elapsed_ns'] for r in runs), runs=runs)
        if args[-1]:
            for key in ('frame_us', 'budget_us'):
                result[key] = [x for r in runs for x in r.pop(key)]
        return result
    return sample


def run_case(args, case, cases=CASES, make_source=setup, sample=None):
    sample = sample or measure
    roots = {'A': args.root_a.resolve(), 'B': (args.root_b or args.root_a).resolve()}
    source = make_source(case)
    rom = cases[case]['rom']
    output = args.output / (case + '.json')
    data = dict(case=case, spec=cases[case], environment={**environment(args.sigma), 'affinity': affinity()},
                started=datetime.now(timezone.utc).isoformat(), warmup=args.warmup,
                frames=args.frames, status='incomplete', pairs=[], failures=[])

    def inputs():
        return {k: snapshot(root, args.sigma, rom, source) for k, root in roots.items()}

    try:
        data['before'] = inputs()
        for name, digest in data['before']['A']['files'].items():
            if name.startswith(('firmware/', 'build/')) and data['before']['B']['files'].get(name) != digest:
                raise ValueError('different ROM inputs')
        data['start_mss'] = {k: start_hash(root, args.sigma, source, args.warmup)
                             for k, root in roots.items()}
        if data['start_mss']['A'] != data['start_mss']['B']:
            raise ValueError('starting states differ')
        baseline = None
        if args.baseline:
            ref = json.loads((args.baseline / output.name).read_text(encoding='utf-8'))
            if ref['status'] != 'complete' or any(ref[k] != data[k] for k in
                    ('case', 'spec', 'environment', 'frames', 'warmup', 'start_mss')):
                raise ValueError('incompatible baseline')
            if ref['before']['A'] != data['before']['A'] or ref['before']['B'] != ref['before']['A']:
                raise ValueError('different reference inputs')
            baseline = summarize(ref['pairs'])
            if not baseline['stable']:
                raise ValueError('unstable baseline')
        for index in range(10):
            order = 'AB' if index % 2 == 0 else 'BA'
            for attempt in range(2):
                pair = {'normal': {}, 'detail': {}}
                try:
                    for mode in pair:
                        for side in order:
                            pair[mode][side] = sample(roots[side], args.sigma, source,
                                                       args.warmup, args.frames, mode == 'detail')
                    break
                except (ValueError, OSError, subprocess.SubprocessError) as error:
                    data['failures'].append(dict(pair=index+1, mode=mode, side=side,
                                                 reason=str(error), partial=pair))
                    write(output, data)
                    if attempt:
                        raise
            data['pairs'].append(pair)
            write(output, data)
            print(case, index+1, [round(v['elapsed_ns']/1e6, 2)
                                 for v in pair['normal'].values()], order, flush=True)
        if inputs() != data['before']:
            raise ValueError('inputs changed during measurement')
        data['summary'] = summarize(data['pairs'], baseline)
        data['status'] = 'complete'
        print(case, data['summary'], flush=True)
    except Exception as error:
        data['error'] = str(error)
        raise
    finally:
        data['ended'] = datetime.now(timezone.utc).isoformat()
        write(output, data)


def main(cases=CASES, make_source=setup, description=__doc__):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--case', choices=cases, action='append', required=True)
    parser.add_argument('--root-a', type=Path, default=ROOT)
    parser.add_argument('--root-b', type=Path, help='candidate root, requires --baseline')
    parser.add_argument('--baseline', type=Path, help='directory from same-version calibration')
    parser.add_argument('--output', type=Path, required=True, help='new results directory')
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--warmup', type=int, default=120)
    parser.add_argument('--frames', type=int, default=600)
    parser.add_argument('--replays', type=int, default=1, help='processes summed per sample')
    args = parser.parse_args()
    if bool(args.root_b) != bool(args.baseline):
        parser.error('provide --root-b and --baseline together')
    if len(set(args.case)) != len(args.case):
        parser.error('duplicate case')
    if not 0 <= args.warmup <= 36000 or not 1 <= args.frames <= 36000:
        parser.error('invalid warmup or frame count')
    if not 1 <= args.replays <= 10:
        parser.error('invalid replay count')
    sample = None
    if args.replays > 1:
        cases = {k: {**v, 'replays': args.replays} for k, v in cases.items()}
        sample = total(args.replays)
    args.output.mkdir(parents=True)
    for case in args.case:
        run_case(args, case, cases, make_source, sample)


if __name__ == '__main__':
    main()
