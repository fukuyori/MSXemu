"""Paired RGB benchmark for full-screen scrolling. MIT 2027 fukuyori."""
from perf_compare import main
from rgb_full import full

CASES = {
    name + '-full': dict(machine=machine, rom=f'build/fixtures/{name}-demo.rom',
                         video='ntsc', lines=212, screen='g4-scroll', psg='sustain', fm=False)
    for name, machine in [('msx2', 'msx2'), ('msx2plus', 'msx2+')]
}


def setup(case):
    return full(case.removesuffix('-full'), 'g4', False)


if __name__ == '__main__':
    main(CASES, setup, __doc__)
