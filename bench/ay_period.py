"""Remove or restore cached AY tone periods in an independent build copy. MIT 2026 fukuyori.

The product caches the periods since #4817. revert() prepares the reference
that derives them from the registers at every use.
"""
import argparse
from pathlib import Path

from ay_batch import ONLY, SHARED

ROOT = Path(__file__).resolve().parents[1]
NOTE = '\nMSXemu #4471: ay.fs caches tone periods on reset and writes. state.fs rebuilds them after restore.\n'
RESET, ULA, ENV = ': ZX-RESET ( -- )', '  0 ZX-ULA !', '  reg 13 = IF ZX-ENV-START'
WRITE = '  reg 6 < IF reg 2/ ZX-UPDATE-PERIOD THEN\n'
LOAD = ' 0 OPLL-ZERO-CACHE !'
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


def files(root: Path):
    root = root.resolve(strict=True)
    if ROOT / 'build' not in root.parents:
        raise ValueError('expected a copy below build/')
    vendor = root / 'vendor/forth-sigma'
    paths = vendor / 'ay.fs', root / 'src/state.fs', vendor / 'ORIGIN.md'
    for path in paths:
        if path.resolve(strict=True) != path or path.stat().st_nlink != 1:
            raise ValueError('expected independent files')
    return paths


def apply(root: Path):
    """Restore the cache in a reverted copy. Apply batching first when both are wanted."""
    ay, state, origin = files(root)
    code = once(ay.read_text(encoding='utf8'), PERIOD + '\n', '')
    code = once(code, RESET, CACHE + RESET)
    code = once(code, ULA, '  ZX-REBUILD-PERIODS\n' + ULA)
    code = once(code, ENV, WRITE + ENV)
    loader = once(state.read_text(encoding='utf8'), LOAD, ' ZX-REBUILD-PERIODS' + LOAD)
    note = origin.read_text(encoding='utf8').replace(ONLY, SHARED) + NOTE
    for path, content in ((ay, code), (state, loader), (origin, note)):
        path.write_text(content, encoding='utf8')


def revert(root: Path):
    """Derive the periods at every use again. The definition returns next to ZX-RESET."""
    ay, state, origin = files(root)
    code = once(ay.read_text(encoding='utf8'), WRITE + ENV, ENV)
    code = once(code, '  ZX-REBUILD-PERIODS\n' + ULA, ULA)
    code = once(code, CACHE + RESET, PERIOD + '\n' + RESET)
    loader = once(state.read_text(encoding='utf8'), ' ZX-REBUILD-PERIODS' + LOAD, LOAD)
    note = once(origin.read_text(encoding='utf8'), NOTE, '')
    if '#4470' not in note:
        note = once(note, SHARED, ONLY)
    for path, content in ((ay, code), (state, loader), (origin, note)):
        path.write_text(content, encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--restore', action='store_true', help='apply the cache to a reverted copy')
    args = parser.parse_args()
    (apply if args.restore else revert)(args.root)
