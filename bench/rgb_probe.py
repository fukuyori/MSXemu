"""Measure indexed-line reuse potential without modifying the emulator. MIT 2026 fukuyori."""
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from perf_inputs import setup

ROOT = Path(__file__).resolve().parents[1]


def inject(source, path, old, new):
    code = (ROOT / path).read_text(encoding='utf8')
    marker = 'INCLUDE ' + path
    if source.count(marker) != 1 or code.count(old) != 1:
        raise ValueError(f'check instrumentation point in {path}')
    return source.replace(marker, code.replace(old, new))


def execute(source):
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as folder:
        script = Path(folder)/'probe.fs'
        script.write_text(source + '\n.S BYE\n', encoding='utf8')
        proc = subprocess.run(['sigma', script.relative_to(ROOT)], cwd=ROOT, capture_output=True,
                              text=True, encoding='utf8', errors='replace', timeout=180)
        if proc.returncode or not proc.stdout.strip().endswith('<0>'):
            raise ValueError(proc.stdout + proc.stderr)
        return list(map(int, proc.stdout.strip()[:-3].split()))


# Observe rows before MSK. Only mutable palette changes advance the generation.
HOOK = """
CREATE PREV-PIX 108544 ALLOT
CREATE PREV-TAG 212 CELLS ALLOT PREV-TAG 212 CELLS ERASE
VARIABLE HIT# VARIABLE ROW#
: INDEX-RGB { row rgb table | tag slot old -- }
  1 ROW# +!
  table G7-RGB = IF -1 ELSE PAL-GEN @ 1+ THEN TO tag
  row PICTURE - DUP PREV-PIX + TO old 512 / CELLS PREV-TAG + TO slot
  slot @ tag = IF row 512 old 512 COMPARE 0= IF 1 HIT# +! THEN THEN
  tag slot ! row old 512 MOVE
  row rgb table RAW-RGB ;
"""
PRIME = """
: PRIME 120 0 DO PERF-FRAME LOOP ;
: INTERVAL 120 0 DO PERF-FRAME LOOP ;
PRIME
"""
BENCH = PRIME + """
0 HIT# ! 0 ROW# !
UTIME DROP INTERVAL UTIME DROP SWAP - . ROW# @ . HIT# @ . CR
"""
MICRO = """
CREATE SOURCE-PIX 108544 ALLOT CREATE SOURCE-RGB 434176 ALLOT
PICTURE SOURCE-PIX 108544 MOVE RGB-PICTURE SOURCE-RGB 434176 MOVE
: CONVERT-ALL 120 0 DO 192 0 DO
 I 10 + DUP 512 * PICTURE + SWAP 2048 * RGB-PICTURE + V2-RGB RAW-RGB
 LOOP LOOP ;
: COPY-ALL 120 0 DO 192 0 DO
 I 10 + DUP 512 * DUP PICTURE + 512 ROT SOURCE-PIX + 512 COMPARE IF -24 THROW THEN
 2048 * DUP SOURCE-RGB + SWAP RGB-PICTURE + 2048 MOVE
 LOOP LOOP ;
: CONVERT-TIME UTIME DROP CONVERT-ALL UTIME DROP SWAP - .
 RGB-PICTURE 434176 SOURCE-RGB 434176 COMPARE IF -24 THROW THEN ;
: COPY-TIME UTIME DROP COPY-ALL UTIME DROP SWAP - . ;
CONVERT-TIME COPY-TIME COPY-TIME CONVERT-TIME CONVERT-TIME COPY-TIME COPY-TIME CONVERT-TIME
"""


def run(case):
    source = setup(case)
    source = inject(source, 'src/msx.fs', 'INCLUDE src/v9938.fs', 'VARIABLE PAL-GEN\nINCLUDE src/v9938.fs')
    source = inject(source, 'src/v9938.fs', 'V2-RGB i CELLS + ! ;',
                    'V2-RGB i CELLS + 2DUP @ <> IF 1 PAL-GEN +! THEN ! ;')
    source = inject(source, 'src/v9958.fs', ': INDEX-RGB {', ': RAW-RGB {')
    source = source.replace(': RGB-RESTORE (', HOOK + '\n: RGB-RESTORE (')
    static = case.endswith('-static')
    elapsed, rows, hits, *times = execute(source + BENCH + (MICRO if static else ''))
    result = dict(rows=rows, hits=hits, instrumented_us=elapsed)
    if static:
        assert hits == rows == 192*120
        raw, copy = [times[i] for i in (0, 3, 4, 7)], [times[i] for i in (1, 2, 5, 6)]
        normal = execute(setup(case) + PRIME + 'UTIME DROP INTERVAL UTIME DROP SWAP - . CR\n'*3)
        assert min(raw + copy + normal) > 0
        result.update(raw_us=raw, copy_us=copy, normal_us=normal,
                      potential_pct=100*(median(raw)-median(copy))/median(normal))
    elif case.endswith('-change'):
        assert hits == 0 and rows == 212*120
    return result


if __name__ == '__main__':
    for machine in ('msx2', 'msx2plus'):
        for kind in ('static', 'change', 'demo'):
            name = machine + '-' + kind
            print(json.dumps({name: run(name)}), flush=True)
