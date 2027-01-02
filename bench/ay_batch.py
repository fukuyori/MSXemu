"""Remove or restore period-one AY batching in a disposable build copy. MIT 2026 fukuyori.

The product includes batching and cached tone periods since #4817. Checks
compare it with a copy that steps every clock, which revert() prepares.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ONLY, SHARED = 'Changed only its levels include path.', 'Changed its levels include path.'
NOTE = ('\nMSXemu #4470: ay.fs batches period-one tone transitions within the existing '
        'noise, envelope and caller limits.\n')

OLD_LIMIT = """  3 0 DO I ZX-TONE-PERIOD ZX-TONE-COUNT I CELLS + @ - 1 MAX steps MIN TO steps LOOP"""
NEW_LIMIT = """  3 0 DO
    I ZX-TONE-PERIOD DUP 1 = IF DROP ELSE
      ZX-TONE-COUNT I CELLS + @ - 1 MAX steps MIN TO steps
    THEN
  LOOP"""

OLD_TONE = """    ZX-TONE-COUNT I CELLS + @ steps + TO count
    count I ZX-TONE-PERIOD >= IF 0 TO count ZX-TONE-HIGH I CELLS + DUP @ 0= SWAP ! THEN
    count ZX-TONE-COUNT I CELLS + !"""
NEW_TONE = r"""    I ZX-TONE-PERIOD DUP 1 = IF
      \ The first step clears even a nonzero count left by a period change.
      \ Repeated 0= also normalizes a saved high of 1 to a Forth flag.
      DROP 0 ZX-TONE-COUNT I CELLS + !
      ZX-TONE-HIGH I CELLS + DUP @ 0<> steps 1 AND NEGATE XOR SWAP !
    ELSE
      ZX-TONE-COUNT I CELLS + @ steps + TO count
      count <= IF 0 TO count ZX-TONE-HIGH I CELLS + DUP @ 0= SWAP ! THEN
      count ZX-TONE-COUNT I CELLS + !
    THEN"""


def files(root: Path):
    """Return ay.fs and its provenance in an existing build subdirectory."""
    root = Path(root).resolve(strict=True)
    build = ROOT / 'build'
    if build not in root.parents:
        raise ValueError('expected a copy below build/')
    vendor = root / 'vendor' / 'forth-sigma'
    ay = vendor / 'ay.fs'
    origin = vendor / 'ORIGIN.md'
    for path in (ay, origin):
        if not path.resolve(strict=True).is_relative_to(root) or path.stat().st_nlink != 1:
            raise ValueError('expected independent files in the trial copy')
    return ay, origin


def swap(code, pairs):
    for old, new in pairs:
        if code.count(old) != 1:
            raise ValueError('unexpected AY source or change already made')
        code = code.replace(old, new)
    return code


def apply(root: Path):
    """Restore batching in a reverted copy. Apply it before the tone periods."""
    ay, origin = files(root)
    code = swap(ay.read_text(encoding='utf8'), ((OLD_LIMIT, NEW_LIMIT), (OLD_TONE, NEW_TONE)))
    note = origin.read_text(encoding='utf8').replace(ONLY, SHARED) + NOTE
    ay.write_text(code, encoding='utf8')
    origin.write_text(note, encoding='utf8')


def revert(root: Path):
    """Step period-one tones every clock again. Revert the tone periods first."""
    ay, origin = files(root)
    code = swap(ay.read_text(encoding='utf8'), ((NEW_TONE, OLD_TONE), (NEW_LIMIT, OLD_LIMIT)))
    note = swap(origin.read_text(encoding='utf8'), ((NOTE, ''),))
    if '#4471' not in note:
        note = swap(note, ((SHARED, ONLY),))
    ay.write_text(code, encoding='utf8')
    origin.write_text(note, encoding='utf8')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--restore', action='store_true', help='apply batching to a reverted copy')
    args = parser.parse_args()
    (apply if args.restore else revert)(args.root)
