"""Rotating benchmark with the calibration inside each round. MIT 2027 fukuyori.

Every round runs the base twice (A and A2) and each candidate once, so the
same-version difference is sampled under the same conditions as the comparison.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import median
import subprocess
import time

from game_replay import workload
from perf_compare import METRICS, ROOT, affinity, delays, percentile, total, write
from perf_evidence import environment, snapshot, start_hash
from perf_games import prepared
from perf_inputs import CASES, setup
from perf_timing import measure

ROUNDS, DETAIL = 10, 2
# One process per sample keeps the whole session short. Scenes last 1.0 to 5.2 s.
SCENES = dict.fromkeys(('a1', 'a2', 'b1', 'b2', 'b3', 'c1', 'c2', 'c3'), 1)


def affordable(now, deadline, previous):
    """Start an attempt only if it should end in time. Unknown cases assume 3 minutes."""
    return deadline is None or now + (previous or 180) <= deadline


def order(sides, index):
    """Rotate the start, then reverse, so that no side keeps one position."""
    k = index % len(sides)
    seq = sides[k:] + sides[:k]
    return seq[::-1] if index // len(sides) % 2 else seq


def summarize(rounds, details, names):
    if len(rounds) != ROUNDS or len(details) != DETAIL:
        raise ValueError('incomplete rounds')
    sides = ('A', 'A2', *names)
    times = {s: [r[s]['elapsed_ns'] for r in rounds] for s in sides}
    if min(map(min, times.values())) <= 0:
        raise ValueError('invalid interval')
    if any(d[s]['budget_us'] != d['A']['budget_us'] for d in details for s in sides):
        raise ValueError('different frame budgets')

    def savings(side):
        return [100 * (a - b) / a for a, b in zip(times['A'], times[side], strict=True)]

    late = [{s: delays(d[s]) for s in sides} for d in details]
    calibration = savings('A2')
    noise = percentile(list(map(abs, calibration)), 90)
    width = {k: max(abs(d['A2'][k] - d['A'][k]) for d in late) for k in METRICS}
    result = dict(calibration_pct=calibration, absolute_p90_pct=noise, stable=noise <= 2,
                  delay_width=width, candidates={})
    for name in names:
        saved = savings(name)
        change = {k: median(d[name][k] - d['A'][k] for d in late) for k in METRICS}
        new = Counter(i for d in late for i in set(d[name]['late']) - set(d['A']['late']))
        repeated = sorted(i for i, n in new.items() if n >= 2)
        secondary = (result['stable'] and not repeated and median(saved) >= -2
                     and all(change[k] <= width[k] for k in METRICS))
        result['candidates'][name] = dict(
            savings_pct=saved, median_pct=median(saved), wins=sum(x > 0 for x in saved),
            delay_change=change, repeated_new_overruns=repeated, secondary_ok=secondary,
            primary_ok=secondary and median(saved) >= 5 and sum(x > 0 for x in saved) >= 9)
    return result


def plan(case, frames):
    """Return the ROM, workload source, warm-up, frame count, sampler and metadata."""
    if case in SCENES:
        base, spec, _, length = workload(case)
        sample = total(SCENES[case]) if SCENES[case] > 1 else measure
        return base + '/cart.rom', prepared(case), 0, length, sample, {**spec, 'replays': SCENES[case]}
    # Rewriting cases cost several times more per frame, so they run half as long.
    length = frames or (300 if case.endswith('-change') else 600)
    return CASES[case]['rom'], setup(case), 120, length, measure, CASES[case]


def attempt(args, case, roots, output):
    rom, source, warmup, frames, sample, spec = plan(case, args.frames)
    sides = ['A', *roots, 'A2']
    where = {'A': ROOT, 'A2': ROOT, **roots}
    data = dict(case=case, spec=spec, environment={**environment(args.sigma), 'affinity': affinity()},
                started=datetime.now(timezone.utc).isoformat(), warmup=warmup, frames=frames,
                status='incomplete', rounds=[], details=[], failures=[])

    def inputs():
        return {k: snapshot(where[k], args.sigma, rom, source) for k in ('A', *roots)}

    try:
        data['before'] = inputs()
        for name, digest in data['before']['A']['files'].items():
            if name.startswith(('firmware/', 'build/')) and any(
                    data['before'][k]['files'].get(name) != digest for k in roots):
                raise ValueError('different ROM inputs')
        data['start_mss'] = {k: start_hash(where[k], args.sigma, source, warmup)
                             for k in ('A', *roots)}
        if len(set(data['start_mss'].values())) != 1:
            raise ValueError('starting states differ')
        for index in range(ROUNDS + DETAIL):
            detail = index >= ROUNDS
            sequence = order(sides, index)
            for again in range(2):
                runs = {}
                try:
                    for side in sequence:
                        runs[side] = sample(where[side], args.sigma, source, warmup, frames, detail)
                    break
                except (ValueError, OSError, subprocess.SubprocessError) as error:
                    data['failures'].append(dict(round=index + 1, side=side, reason=str(error)))
                    write(output, data)
                    if again:
                        raise
            data['details' if detail else 'rounds'].append(runs)
            write(output, data)
            print(case, index + 1, ''.join(s[0] if s in ('A', 'A2') else s[0].upper() for s in sequence),
                  {s: round(runs[s]['elapsed_ns'] / 1e6, 1) for s in sides}, flush=True)
        if inputs() != data['before']:
            raise ValueError('inputs changed during measurement')
        data['summary'] = summarize(data['rounds'], data['details'], list(roots))
        data['status'] = 'complete'
    except Exception as error:
        data['error'] = str(error)
        raise
    finally:
        data['ended'] = datetime.now(timezone.utc).isoformat()
        write(output, data)
    return data['summary']


def settled(folders):
    """Map each case to its first stable report, so a later session can skip it."""
    found = {}
    for folder in folders:
        for path in sorted(Path(folder).glob('*-[0-9].json')):
            data = json.loads(path.read_text(encoding='utf-8'))
            if data.get('status') == 'complete' and data['summary']['stable']:
                found.setdefault(data['case'], path)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--case', choices=[*CASES, *SCENES], action='append', required=True)
    parser.add_argument('--candidate', action='append', required=True, metavar='NAME=ROOT')
    parser.add_argument('--output', type=Path, required=True, help='new results directory')
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--frames', type=int, help='override the length of diagnostic cases')
    parser.add_argument('--retries', type=int, default=5, help='extra attempts when unstable')
    parser.add_argument('--minutes', type=float, help='do not start attempts that would end later')
    parser.add_argument('--skip-done', type=Path, action='append', default=[], metavar='DIR',
                        help='earlier results directory; its stable cases are not run again')
    args = parser.parse_args()
    roots = {}
    for item in args.candidate:
        name, _, path = item.partition('=')
        if not name.isalnum() or name in ('A', 'A2') or name in roots or not Path(path).is_dir():
            parser.error('bad candidate: ' + item)
        roots[name] = Path(path).resolve()
    if len(set(args.case)) != len(args.case) or not 0 <= args.retries <= 5:
        parser.error('duplicate case or invalid retry count')
    if args.frames is not None and not 1 <= args.frames <= 36000:
        parser.error('invalid frame count')
    if args.minutes is not None and not 0 < args.minutes <= 600:
        parser.error('invalid time limit')
    earlier = settled(args.skip_done)
    args.output.mkdir(parents=True)
    deadline = None if args.minutes is None else time.monotonic() + args.minutes * 60
    for case in args.case:
        if case in earlier:
            print(case, 'DONE EARLIER', earlier[case].as_posix(), flush=True)
            continue
        spent = None
        for number in range(1, args.retries + 2):
            if not affordable(time.monotonic(), deadline, spent):
                print(case, 'OUT OF TIME before attempt', number, flush=True)
                break
            began = time.monotonic()
            try:
                summary = attempt(args, case, roots, args.output / f'{case}-{number}.json')
            except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
                # The report keeps the reason. Later cases still deserve their turn.
                print(case, 'FAILED', error, flush=True)
                break
            spent = time.monotonic() - began
            print(case, 'attempt', number, 'calibration p90', round(summary['absolute_p90_pct'], 3),
                  'stable' if summary['stable'] else 'unstable',
                  {k: (round(v['median_pct'], 2), v['wins'], v['primary_ok'], v['secondary_ok'])
                   for k, v in summary['candidates'].items()}, flush=True)
            if summary['stable']:
                break
        else:
            print(case, 'NO VALUE', flush=True)
    done = settled([*args.skip_done, args.output])
    print('PENDING', ' '.join(c for c in args.case if c not in done) or 'none', flush=True)


if __name__ == '__main__':
    main()
