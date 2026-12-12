"""Generate an MIT-licensed S#1 paired-read probe; no game data.

MIT copyright 2026 fukuyori. Output is a new directory.
"""
from pathlib import Path
import argparse
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
out=a.output.resolve()
out.mkdir(parents=True,exist_ok=False)
for enabled in (0,1):
 c=bytearray()
 def emit(*values):c.extend(values)
 def reg(n,v):emit(0x3e,v,0xd3,0x99,0x3e,0x80+n,0xd3,0x99)
 emit(0xf3,0x31,0,0xf0)
 for n,v in ((0,16 if enabled else 0),(1,0x40),(9,128),(19,100),(23,0),(15,1)):reg(n,v)
 emit(0x21,0,0xc0,0x01,0,0x10) # HL=C000, BC=4096 pairs
 loop=0x4010+len(c)
 # Each pair reads S#1 twice, with only LD D,A between the reads.
 emit(0xdb,0x99,0x57,0xdb,0x99,0x77,0x23,0x72,0x23,0x0b,0x78,0xb1,0xc2,loop&255,loop>>8)
 emit(0x3e,0xa5,0x32,0,0xe0,0x18,0xfe)
 rom=b'AB\x10\x40'+bytes(12)+c
 (out/f'ie1-{enabled}.rom').write_bytes(rom+bytes(32768-len(rom)))
 prefix=(out/f'ref-{enabled}').as_posix()
 tcl=f'''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
proc finish {{}} {{
 set f [open {{{prefix}.bin}} wb]; fconfigure $f -translation binary
 puts -nonewline $f [debug read_block memory 49152 8192]; close $f
 set f [open {{{prefix}.done}} w]; puts $f [debug read memory 57344]; close $f
 exit
}}
after time 10 finish
set power on
'''
 (out/f'ref-{enabled}.tcl').write_text(tcl,encoding='utf-8')
 code=f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {(out/f'ie1-{enabled}.rom').as_posix()}" LOAD-CART MSX-RESET
: GO 300 0 DO RUN-FRAME LOOP ; GO
CREATE RESULT 8192 ALLOT
: COPY 8192 0 DO 49152 I + READ RESULT I + C! LOOP ; COPY
S" {(out/f'sigma-{enabled}.bin').as_posix()}" W/O BIN CREATE-FILE THROW >R RESULT 8192 R@ WRITE-FILE THROW R> CLOSE-FILE THROW
." done=" 57344 READ . CR .S BYE
'''
 (out/f'sigma-{enabled}.fs').write_text(code,encoding='utf-8')
