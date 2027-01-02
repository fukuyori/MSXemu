"""Functional AY candidate checks, including cross-version restores. MIT 2026 fukuyori."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import ay_batch
import ay_period
from perf_inputs import CASES, setup
from perf_oracle import ROOT, compare
from test_ay_batch import PROBE, VENDOR

sys.path.insert(0, str(ROOT / 'tests'))
from state_formats import sigmsx02

SIGMA = os.environ.get('SIGMA', 'sigma')
CANDIDATES = {'batch': (ay_batch,), 'period': (ay_period,), 'both': (ay_batch, ay_period)}


def copy(root):
    for directory in ('src', 'vendor', 'firmware'):
        shutil.copytree(ROOT / directory, root / directory)
    (root / 'build/fixtures').mkdir(parents=True)
    for rom in {case['rom'] for case in CASES.values()}:
        shutil.copyfile(ROOT / rom, root / rom)


def execute(root, source, expected):
    script = root / 'check.fs'
    script.write_text(source, encoding='utf8')
    proc = subprocess.run([SIGMA, script.name], cwd=root, capture_output=True, timeout=60)
    if proc.returncode or proc.stdout.split() != expected.split():
        raise RuntimeError((proc.stdout, proc.stderr))


def check(name, frames):
    with tempfile.TemporaryDirectory(dir=ROOT / 'build') as folder:
        # The product has both changes. `plain` has neither and is the reference.
        plain, root = Path(folder) / 'plain', Path(folder) / 'candidate'
        for target in (plain, root):
            copy(target)
        ay_period.revert(plain)
        ay_batch.revert(plain)

        execute(plain, '1 CONSTANT REFERENCE?\n' + PROBE, b'1 <0>')
        expected = (plain / 'probe.bin').read_bytes()
        if len(expected) != 375032:
            raise ValueError('short reference')
        (plain / 'probe.bin').unlink()

        # Preserve the unmasked high bytes. No emulated time passes between
        # direct writes and saving. Both roots load the same external files.
        source = setup('msx2plus-static')
        execute(plain, source + """
PERF-FRAME
240 ZX-REGS 1 CELLS + ! 255 ZX-REGS 3 CELLS + ! 241 ZX-REGS 5 CELLS + !
0 ZX-REGS ! 255 ZX-REGS 2 CELLS + ! 7 ZX-REGS 4 CELLS + !
S" upper.mss" MSX-SAVE .S BYE
""", b'<0>')
        (plain / 'legacy.mss').write_bytes(sigmsx02((plain / 'upper.mss').read_bytes()))
        # `both` is the unchanged copy of the product. The others drop one change.
        if name != 'both':
            ay_period.revert(root)
        if name == 'period':
            ay_batch.revert(root)
            ay_period.apply(root)
        if (root / VENDOR / 'LICENSE').read_bytes() != (ROOT / VENDOR / 'LICENSE').read_bytes():
            raise ValueError('vendor license changed')
        note = (root / VENDOR / 'ORIGIN.md').read_text(encoding='utf8')
        for module, task in ((ay_batch, '#4470'), (ay_period, '#4471')):
            if (task in note) != (module in CANDIDATES[name]):
                raise ValueError('incorrect provenance')
        execute(root, '0 CONSTANT REFERENCE?\n' + PROBE,
                b'1 <0>' if name == 'period' else b'12 <0>')
        if (root / 'probe.bin').read_bytes() != expected:
            raise ValueError('AY state or PCM mismatch')
        for file in ('upper.mss', 'legacy.mss'):
            load = f'S" {(plain / file).as_posix()}" MSX-LOAD\n'
            compare(plain, root, SIGMA, source + load, 16, 7)
            print(name, file, 'OK', flush=True)
        for case in CASES:
            report = compare(plain, root, SIGMA, setup(case), frames, timeout=300)
            print(name, case, report['frames'], report['pcm_bytes'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frames', type=int, default=120)
    parser.add_argument('--candidate', choices=CANDIDATES)
    args = parser.parse_args()
    for candidate in ([args.candidate] if args.candidate else CANDIDATES):
        check(candidate, args.frames)
