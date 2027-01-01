"""Paired RGB benchmark for full-screen scrolling and recovery. MIT 2027 fukuyori."""
from perf_compare import main
from rgb_full import full

CASES = {
    f'{name}-{kind}': dict(machine=machine, rom=f'build/fixtures/{name}-demo.rom',
                           video='ntsc', lines=212, screen=screen, psg='sustain', fm=False)
    for name, machine in [('msx2', 'msx2'), ('msx2plus', 'msx2+')]
    for kind, screen in [('full', 'g4-scroll'), ('recovery', 'g4-scroll14-still10')]
}


def setup(case):
    machine, _, kind = case.partition('-')
    return full(machine, 'g4', kind == 'recovery')


if __name__ == '__main__':
    main(CASES, setup, __doc__)
