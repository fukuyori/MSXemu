"""Paired RGB benchmark for partial scrolling. MIT 2027 fukuyori."""
from perf_compare import main
from rgb_partial import partial

CASES = {
    name + '-partial': dict(machine=machine, rom=f'build/fixtures/{name}-demo.rom',
                            video='ntsc', lines=212, screen='partial', psg='sustain',
                            fm=False, fixed_rows=[64, 8, 64], frames_per_step=8)
    for name, machine in [('msx2', 'msx2'), ('msx2plus', 'msx2+')]
}


def setup(case):
    return partial(case.removesuffix('-partial'))


if __name__ == '__main__':
    main(CASES, setup, __doc__)
