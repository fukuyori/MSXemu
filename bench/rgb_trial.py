"""Apply the indexed RGB experiment to a disposable build copy. MIT 2026 fukuyori."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = r"""
CREATE RC-TAGS 212 CELLS ALLOT
CREATE RC-PIX 108544 ALLOT
CREATE RC-OUT 434176 ALLOT
VARIABLE RC-GEN VARIABLE RC-ROWS VARIABLE RC-HITS VARIABLE RC-SKIP
\ Games may change display registers in every frame. Drop the stored rows, but
\ keep the sampling counters and pause, or conversion would never be paused.
: RC-FLUSH ( -- ) RC-TAGS 212 CELLS ERASE 1 RC-GEN ! ;
: RC-CLEAR ( -- ) RC-FLUSH 0 RC-ROWS ! 0 RC-HITS ! 0 RC-SKIP ! ;
RC-CLEAR
: RC-ADVANCE ( -- )
 RC-GEN @ 2147483647 = IF RC-CLEAR ELSE 1 RC-GEN +! THEN ;
"""

CACHE = r"""
\ Provisional cost model: require one hit per eight conversions over two screens.
: RC-SAMPLE ( -- )
 1 RC-ROWS +! RC-ROWS @ 424 = IF
  RC-HITS @ 8 * 424 < IF 1696 RC-SKIP ! THEN
  0 RC-ROWS ! 0 RC-HITS !
 THEN ;
: RC-INDEX { row rgb table | tag slot old saved -- }
 RC-SKIP @ IF -1 RC-SKIP +! row rgb table INDEX-RGB EXIT THEN
 table G7-RGB = IF -1 ELSE RC-GEN @ THEN TO tag
 row PICTURE - DUP RC-PIX + TO old 512 / CELLS RC-TAGS + TO slot
 rgb RGB-PICTURE - RC-OUT + TO saved
 slot @ tag = IF row 512 old 512 COMPARE 0= IF
  saved rgb 2048 MOVE 1 RC-HITS +! RC-SAMPLE EXIT
 THEN THEN
 row rgb table INDEX-RGB
 row old 512 MOVE rgb saved 2048 MOVE tag slot ! RC-SAMPLE ;
"""


def apply(root: Path):
    root = root.resolve()
    build = ROOT / 'build'
    if build.resolve() != build or root == build or not root.is_relative_to(build):
        raise ValueError('expected disposable copy under build/')
    edits = {
        'v9938.fs': [
            (': PAL-RGB!', STATE + ': PAL-RGB!'),
            ('V2-RGB i CELLS + ! ;', 'V2-RGB i CELLS + 2DUP @ <> IF RC-ADVANCE THEN ! ;'),
            (': PAL-ALL ( -- )', ': PAL-ALL ( -- ) RC-CLEAR'),
            (': V2-RESET ( -- )', ': V2-RESET ( -- ) RC-CLEAR'),
            (' value reg VREG + C!', ''' reg 2 < reg 9 = OR reg 25 = OR IF
  value reg VR@ <> IF RC-FLUSH THEN
 THEN
 value reg VREG + C!'''),
            ('THEN INDEX-RGB ;', 'THEN RC-INDEX ;')],
        'v9958.fs': [
            ('\\ Used only to migrate', CACHE + '\\ Used only to migrate'),
            ('THEN INDEX-RGB\n', 'THEN RC-INDEX\n')],
    }
    changes = {}
    for name, rules in edits.items():
        path = root / 'src' / name
        if path.resolve() != path or path.stat().st_nlink != 1:
            raise ValueError(f'not an independent copy: {path}')
        source = path.read_text(encoding='utf8')
        for before, after in rules:
            if source.count(before) != 1:
                raise ValueError(f'check {name}: {before}')
            source = source.replace(before, after)
        changes[path] = source
    for path, source in changes.items():
        path.write_text(source, encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    apply(parser.parse_args().root)
