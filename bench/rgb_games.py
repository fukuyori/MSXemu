"""Count RGB reuse decisions per frame in private replays. MIT 2027 fukuyori."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
import json
from pathlib import Path
import shutil
import tempfile

from game_replay import ROOT, workload
from rgb_partial import inject, inspect
from rgb_trial import apply

SCENES = ('b1', 'b2', 'b3', 'c1', 'c2', 'c3')
COUNTERS = ('T-SAVE', 'T-SKIP', 'T-HIT', 'T-SAME', 'T-YJK', 'T-PAL', 'T-CLEAR',
            'T-R0', 'T-R1', 'T-R9', 'T-R25')
# Compare each indexed row with the previous frame even while the trial pauses.
# T-GEN counts palette changes and, unlike RC-GEN, is never reset by RC-FLUSH.
PROBE = r"""
CREATE T-PIX 108544 ALLOT CREATE T-TAG 212 CELLS ALLOT T-TAG 212 CELLS ERASE
: T-PROBE { row table | tag slot old -- }
 table G7-RGB = IF -1 ELSE T-GEN @ THEN TO tag
 row PICTURE - DUP T-PIX + TO old 512 / CELLS T-TAG + TO slot
 slot @ tag = IF row 512 old 512 COMPARE 0= IF 1 T-SAME +! THEN THEN
 tag slot ! row old 512 MOVE ;
"""
FIELDS = ('saved', 'skipped', 'hits', 'same', 'yjk', 'palette', 'clears', 'r0', 'r1', 'r9', 'r25')


def instrument(root):
    path = root / 'src/v9938.fs'
    s = path.read_text(encoding='utf8')
    for before, after in [
            (': RC-FLUSH ( -- )', ' '.join('VARIABLE ' + w for w in COUNTERS) +
             ' VARIABLE T-GEN 1 T-GEN !\n: RC-FLUSH ( -- ) 1 T-CLEAR +!'),
            ('<> IF RC-ADVANCE THEN', '<> IF 1 T-GEN +! 1 T-PAL +! RC-ADVANCE THEN'),
            ('value reg VR@ <> IF RC-FLUSH THEN', """value reg VR@ <> IF RC-FLUSH
   reg 0 = IF 1 T-R0 +! THEN reg 1 = IF 1 T-R1 +! THEN
   reg 9 = IF 1 T-R9 +! THEN reg 25 = IF 1 T-R25 +! THEN THEN""")]:
        if s.count(before) != 1:
            raise ValueError(before)
        s = s.replace(before, after)
    path.write_text(s, encoding='utf8')
    inject(root, ': RC-SAMPLE', PROBE + ': RC-SAMPLE')
    inject(root, '{ row rgb table | tag slot old saved -- }',
           '{ row rgb table | tag slot old saved -- } row table T-PROBE')
    inject(root, 'row old 512 MOVE rgb saved', '1 T-SAVE +! row old 512 MOVE rgb saved')
    inject(root, '-1 RC-SKIP +!', '1 T-SKIP +! -1 RC-SKIP +!')
    inject(root, '1 RC-HITS +!', '1 T-HIT +! 1 RC-HITS +!')
    inject(root, 'vy rgb YJK-SCROLL', '1 T-YJK +! vy rgb YJK-SCROLL')


def count(scene):
    base, _, source, frames = workload(scene)
    with tempfile.TemporaryDirectory(dir=ROOT / 'build') as tmp:
        root = Path(tmp)
        for name in ('src', 'vendor', 'firmware', base):
            shutil.copytree(ROOT / name, root / name)
        apply(root)
        instrument(root)
        words = ' '.join(f'0 {w} !' for w in COUNTERS)
        shown = ' '.join(f'{w} @ .' for w in COUNTERS)
        values = inspect(root, source + f"""
: OBSERVE {frames} 0 DO {words} PERF-FRAME {shown} CR LOOP ;
OBSERVE
""")
    rows = [dict(zip(FIELDS, r)) for r in zip(*[iter(values)] * len(FIELDS), strict=True)]
    if len(rows) != frames:
        raise ValueError('incomplete frame log')
    return rows


def kind(row):
    """Classify the change from the previous frame by the share of identical rows."""
    total = row['saved'] + row['skipped'] + row['hits']
    if not total:
        return 'yjk' if row['yjk'] else 'blank'
    share = row['same'] / total
    return 'still' if share >= .9 else 'partial' if share >= .125 else 'changed'


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True)
    with ThreadPoolExecutor(len(SCENES)) as pool:
        for scene, rows in zip(SCENES, pool.map(count, SCENES)):
            (a.out / (scene + '.json')).write_text(json.dumps(rows), encoding='utf8')
            kinds = [kind(r) for r in rows]
            print(scene, len(rows), {k: sum(r[k] for r in rows) for k in FIELDS},
                  {k: kinds.count(k) for k in dict.fromkeys(kinds)})
            print('  ', ' '.join(f'{k}x{len(list(g))}' for k, g in groupby(kinds)))
