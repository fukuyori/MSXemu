"""Generate a logical-input/RAM/instruction probe. MIT copyright 2026 fukuyori.

Run the generated probe.fs with normal player options, --load-state,
--frames (1..600), and --save-on-exit. No game data is generated or bundled.
"""
import argparse
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True, help='new output directory')
    p.add_argument('--row8', type=int, default=223, help='active-low input mask; 223=up, 255=neutral')
    p.add_argument('--trace-budget', type=int, default=12000, help='instructions after first-frame row-8 read')
    a = p.parse_args()
    if not 0 <= a.row8 <= 255 or not 1 <= a.trace_budget <= 100000:
        p.error('row8 must be 0..255; trace-budget must be 1..100000')
    out = a.output.resolve()
    if '"' in str(out) or any(ord(c) < 32 for c in str(out)):
        p.error('unsupported output path characters')
    out.mkdir(parents=True, exist_ok=False)
    code = '''INCLUDE src/player.fs
ALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
CREATE ORIGINAL-OPS 256 CELLS ALLOT MAIN-OPS ORIGINAL-OPS 256 CELLS MOVE
VARIABLE TRACE-BUDGET VARIABLE FIRST-FRAME VARIABLE RAM-FILE
CREATE RAM-COPY 16384 ALLOT
: STEP-TRACE { op -- }
 TRACE-BUDGET @ 0> IF IO-CYCLE @ >R
  ." T " VFRAMES @ . R.PC @ 1- 65535 AND . op .
  R.A @ . R.F @ . R.BC @ . R.DE @ . R.HL @ . R.SP @ .
  R.SP @ READ R.SP @ 1+ READ 8 LSHIFT OR . R.IX @ . R.IY @ .
  R.PC @ READ . R.PC @ 1+ READ . R.PC @ 2 + READ . CR
  -1 TRACE-BUDGET +! R> IO-CYCLE !
 THEN ORIGINAL-OPS op CELLS + @ EXECUTE ;
: INPUT-TRACE { port | value -- }
 port PORT-READ TO value
 port 255 AND 169 = PPI-C@ 15 AND 8 = AND IF
  ." IN " VFRAMES @ . R.PC @ . value . CR
  VFRAMES @ FIRST-FRAME @ = IF TRACE-LIMIT TRACE-BUDGET ! THEN
 THEN value ;
: RECORD-FRAME IO-CYCLE @ >R
 ." F " VFRAMES @ . CYCLES @ . 0 PICTURE 108544 CRC32 . CR
 16384 0 DO I 49152 + READ RAM-COPY I + C! LOOP
 RAM-COPY 16384 RAM-FILE @ WRITE-FILE THROW R> IO-CYCLE ! ;
'''.replace('TRACE-LIMIT', str(a.trace_budget))
    for op in range(256):
        code += f": PROBE-OP-{op} {op} STEP-TRACE ; ' PROBE-OP-{op} MAIN-OPS {op} CELLS + !\n"
    code += f'''
: PROBE-MAIN
 BEGIN NEXT-ARG DUP WHILE OPTION REPEAT 2DROP
 HELP-ONLY @ IF
  ." Logical input probe; --frames 1..600 and --save-on-exit FILE required." CR
  USAGE EXIT THEN
 LIMIT-FRAMES @ 1 601 WITHIN 0= SAVE-EXIT-PATH# @ 0= OR IF BAD-OPTION THROW THEN
 TRUE HEADLESS ! CONFIGURE
 VFRAMES @ FIRST-FRAME ! KEYROWS 16 255 FILL JOYS 2 255 FILL
 {a.row8} KEYROWS 8 + C!
 S" {out.as_posix()}/ram.bin" W/O BIN CREATE-FILE THROW RAM-FILE !
 ['] INPUT-TRACE PORT-IN-XT !
 RECORD-FRAME LIMIT-FRAMES @ 0 DO RUN-FRAME RECORD-FRAME LOOP
 RAM-FILE @ CLOSE-FILE THROW
 SAVE-EXIT-PATH SAVE-EXIT-PATH# @ MSX-SAVE
 ." DONE" CR ;
PROBE-MAIN .S BYE
'''
    (out / 'probe.fs').write_text(code, encoding='utf-8')
    (out / 'parameters.json').write_text(json.dumps({'row8': a.row8, 'trace_budget': a.trace_budget}, indent=2), encoding='utf-8')
    print(out / 'probe.fs')


if __name__ == '__main__':
    main()
