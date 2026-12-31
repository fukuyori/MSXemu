"""Apply the tone period experiment to an independent build copy. MIT 2026 fukuyori."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PERIOD = ': ZX-TONE-PERIOD ( channel -- steps ) 2 * DUP ZX-R@ SWAP 1+ ZX-R@ 15 AND 8 LSHIFT OR 1 MAX ;'
CACHE = PERIOD.replace('ZX-TONE-PERIOD', 'ZX-CALC-PERIOD') + """
CREATE ZX-PERIODS 3 CELLS ALLOT
: ZX-TONE-PERIOD ( channel -- steps ) CELLS ZX-PERIODS + @ ;
: ZX-UPDATE-PERIOD ( channel -- )
  DUP ZX-CALC-PERIOD SWAP CELLS ZX-PERIODS + ! ;
: ZX-REBUILD-PERIODS ( -- ) 3 0 DO I ZX-UPDATE-PERIOD LOOP ;
"""


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'unexpected source or duplicate patch: {old}')
    return source.replace(old, new)


def apply(root: Path):
    root = root.resolve(strict=True)
    if ROOT / 'build' not in root.parents:
        raise ValueError('expected a copy below build/')
    vendor = root / 'vendor/forth-sigma'
    ay, state, origin = vendor / 'ay.fs', root / 'src/state.fs', vendor / 'ORIGIN.md'
    for path in (ay, state, origin):
        if path.resolve(strict=True) != path or path.stat().st_nlink != 1:
            raise ValueError('expected independent files')
    code = once(ay.read_text(encoding='utf8'), PERIOD + '\n', '')
    code = once(code, ': ZX-RESET ( -- )', CACHE + ': ZX-RESET ( -- )')
    code = once(code, '  0 ZX-ULA !', '  ZX-REBUILD-PERIODS\n  0 ZX-ULA !')
    code = once(code, '  reg 13 = IF ZX-ENV-START',
                '  reg 6 < IF reg 2/ ZX-UPDATE-PERIOD THEN\n  reg 13 = IF ZX-ENV-START')
    loader = once(state.read_text(encoding='utf8'), ' 0 OPLL-ZERO-CACHE !',
                  ' ZX-REBUILD-PERIODS 0 OPLL-ZERO-CACHE !')
    note = origin.read_text(encoding='utf8').replace(
        'Changed only its levels include path.', 'Changed its levels include path.')
    note += '\nTrial #4471: ay.fs caches tone periods on reset and writes. state.fs rebuilds them after restore.\n'
    for path, content in ((ay, code), (state, loader), (origin, note)):
        path.write_text(content, encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    apply(parser.parse_args().root)
