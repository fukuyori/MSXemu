"""Random mid-scanline VRAM/register writes: compare two source trees. MIT 2026 fukuyori

usage, from the repository root: vdp_midscan.py ROOT-A ROOT-B
"""
import hashlib, subprocess, sys
from pathlib import Path
SRC = '''INCLUDE src/msx.fs
REQUIRE-EXTENSION ALSO EXTENSION TRUE DIAGNOSTICS-TO-STDERR TRUE STDOUT-BINARY THROW PREVIOUS
ALSO Z80 ALSO MSX DEFINITIONS DECIMAL
VARIABLE SEED %d SEED !
: RND ( n -- 0..n-1 ) SEED @ 1103515245 * 12345 + $7FFFFFFF AND DUP SEED ! 8 RSHIFT SWAP MOD ;
VARIABLE SUM VARIABLE MID VARIABLE REGW VARIABLE PART
: MIX ( x -- ) SUM @ XOR $100000001B3 * DUP 29 RSHIFT XOR SUM ! ;
: MODE! ( -- )
 4 RND { m -- } m 2 = IF 2 ELSE 0 THEN 0 V-REG!
 m 0= IF 16 ELSE m 3 = IF 8 ELSE 0 THEN THEN
 12 RND 0= IF 0 ELSE 64 THEN OR 4 RND OR 1 V-REG! ;
: EVENT ( -- )
 VDRAW @ 1 256 WITHIN VLINE @ 192 < AND IF 1 MID +! VDRAW @ 7 AND IF 1 PART +! THEN THEN
 10 RND CASE
  0 OF MODE! ENDOF
  1 OF 256 RND 2 6 RND + V-REG! 1 REGW +! ENDOF
  2 OF 256 RND 7 V-REG! 1 REGW +! ENDOF
  3 OF 31 VSTATUS ! ENDOF
  \\ Aim at the name table row under the beam, else anywhere.
  4 OF 2 VR@ 15 AND 1024 * VLINE @ 8 / 32 * + 32 RND + 16383 AND VADDR ! 256 RND V-DATA! ENDOF
  5 OF 2 VR@ 15 AND 1024 * VLINE @ 8 / 32 * + 32 RND + 16383 AND VADDR ! 256 RND V-DATA! ENDOF
  16384 RND VADDR ! 256 RND V-DATA!
 ENDCASE ;
: OBSERVE ( -- )
 VSTATUS @ MIX VDRAW @ MIX VLINE @ MIX
 VLINE @ 192 < IF 32 0 DO PICTURE VLINE @ 256 * + I CELLS + @ MIX LOOP THEN ;
: SETUP ( -- )
 V-RESET 16384 0 DO 256 RND VRAM I + C! LOOP
 \\ Repeated names, zero colours and a few visible sprites.
 768 0 DO 4 RND VRAM 6144 + I + C! LOOP 64 0 DO 16 RND VRAM 8192 + I + C! LOOP
 6 2 V-REG! 128 3 V-REG! 54 5 V-REG! 7 6 V-REG! MODE! ;
VARIABLE T
: FRAME ( -- )
 SETUP 0 T !
 BEGIN T @ 228 262 * < WHILE
  T @ V-TO OBSERVE EVENT 5 RND 0= IF 400 ELSE 40 THEN RND T +!
 REPEAT 228 262 * V-TO OBSERVE PICTURE 49152 STDOUT WRITE-FILE THROW ;
: GO 80 0 DO FRAME LOOP SUM PAD 8 MOVE PAD 8 STDOUT WRITE-FILE THROW
 MID @ . PART @ . REGW @ . ;
GO BYE
'''
a, b = sys.argv[1:3]
bad = 0
for seed in (1, 1983, 4475):
    f = Path(f'build/midscan-{seed}.fs'); f.write_text(SRC % seed, encoding='utf-8')
    out = []
    for root in (a, b):
        r = subprocess.run(['sigma', str(f.resolve())], cwd=root, capture_output=True, stdin=subprocess.DEVNULL)
        assert r.returncode == 0 and len(r.stdout) > 80*49152, (root, r.returncode, r.stdout[-300:], r.stderr[-500:])
        out.append(r.stdout)
    f.unlink(); same = out[0] == out[1]; bad |= not same
    print(seed, 'same' if same else 'DIFFERENT', len(out[0]), 'mid-line events, at non-cell x, table/colour regs:',
          out[0][80*49152+8:].decode(), 'colours', len(set(out[0][:80*49152])), hashlib.sha256(out[0]).hexdigest()[:16])
sys.exit(bad)

