"""Apply the period-one AY prototype to a disposable build copy. MIT 2026 fukuyori."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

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


def apply(root: Path):
    """Change only ay.fs and its provenance in an existing build subdirectory."""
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
    code = ay.read_text(encoding='utf8')
    for old, new in ((OLD_LIMIT, NEW_LIMIT), (OLD_TONE, NEW_TONE)):
        if code.count(old) != 1:
            raise ValueError('unexpected AY source or prototype already applied')
        code = code.replace(old, new)
    note = origin.read_text(encoding='utf8').replace(
        'Changed only its levels include path.', 'Changed its levels include path.')
    note += ('\nTrial #4470: ay.fs batches period-one tone transitions within the existing '
             'noise, envelope and caller limits.\n')
    ay.write_text(code, encoding='utf8')
    origin.write_text(note, encoding='utf8')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    apply(parser.parse_args().root)
