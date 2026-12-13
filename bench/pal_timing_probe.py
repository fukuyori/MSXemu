"""Self-authored PAL/NTSC transition probe, MIT copyright 2026 fukuyori.

Generate independent Sigma/openMSX runners; compare active-line-zero intervals.
The reference uses the existing R07_MSX2 C-BIOS machine, with CPU S#1 reads.
"""
import argparse
import json
from pathlib import Path


def generate(out):
    out.mkdir(parents=True, exist_ok=False)
    root = out.resolve().as_posix()
    code = b'AB\x10\x40' + bytes(12) + bytes.fromhex('f33100f0db99c31440')
    (out / 'poll.rom').write_bytes(code + bytes(32768-len(code)))
    for height in (192, 212):
        ln = 128 if height == 212 else 0
        forth = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/poll.rom" LOAD-CART MSX-RESET
: FRAMES 0 ?DO RUN-FRAME LOOP ; 600 FRAMES
: CHECK-ROM R.PC @ DUP 16404 = SWAP 16406 = OR 0= IF -1 THROW THEN ; CHECK-ROM
{ln} 9 V2-REG! 5 FRAMES
VARIABLE OLD-FRAME VARIABLE COUNTED VARIABLE OLD-CYCLE
VFRAMES @ OLD-FRAME ! CYCLES @ OLD-CYCLE !
: PROBE
 BEGIN COUNTED @ 15 < WHILE
  CYCLES @ 1+ RUN CYCLES @ DEVICES-TO
  VFRAMES @ OLD-FRAME @ <> IF
   VFRAMES @ OLD-FRAME !
   ." ACTIVE " COUNTED @ . V2-EPOCH @ . CR
   1 COUNTED +!
  THEN
  COUNTED @ DUP 3 = OVER 6 = OR OVER 9 = OR SWAP 12 = OR
  VLINE @ 100 = AND IF
   ." WRITE " COUNTED @ . CYCLES @ . CR
   9 VR@ 2 XOR 9 V2-REG! 1 COUNTED +!
  THEN
 REPEAT ; PROBE .S BYE
'''
        (out / f'sigma-{height}.fs').write_text(forth, encoding='utf-8')
        tcl = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
set f [open {ROOT/reference-HEIGHT.tsv} w]
set probe_count 0
set probe_oldy 0
proc probe_start {} {
 global f
 if {[reg PC] ni {16404 16406}} {puts $f ERROR;close $f;exit}
 vdpreg 9 LN
 after time 0.05 probe_tick
}
proc probe_tick {} {
 global f probe_count probe_oldy
 set y [machine_info VDP_msx_y_pos]
 if {$y >= 0 && $y < 2 && $probe_oldy < 0} {
  puts $f "ACTIVE $probe_count [machine_info time]"
  incr probe_count
 }
 set probe_oldy $y
 if {$probe_count in {3 6 9 12} && $y == 100} {
  puts $f "WRITE $probe_count [machine_info time]"
  vdpreg 9 [expr {[vdpreg 9] ^ 2}]
  incr probe_count
 }
 if {$probe_count >= 15} {close $f;exit}
 after time 0.00002 probe_tick
}
after time 10 probe_start
set power on
'''.replace('ROOT', root).replace('HEIGHT', str(height)).replace('LN', str(ln))
        (out / f'reference-{height}.tcl').write_text(tcl, encoding='utf-8')


def compare(out):
    result = {}
    expected = [262, 262, 289, 313, 286, 262, 289, 313, 286, 262]
    for height in (192, 212):
        pair = {}
        for name, scale in [('sigma', 1/228), ('reference', 3579545/228)]:
            rows = (out / f'{name}-{height}.tsv').read_text().splitlines()
            active = [float(r.split()[2]) for r in rows if r.startswith('ACTIVE ')]
            assert len(active) == 11, (name, height, active)
            intervals = [(b-a)*scale for a, b in zip(active, active[1:])]
            assert all(abs(a-b) < 0.5 for a, b in zip(intervals, expected)), (name, height, intervals)
            pair[name] = [round(x, 4) for x in intervals]
        result[str(height)] = pair
    (out / 'comparison.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--compare', action='store_true')
    a = p.parse_args()
    compare(a.output) if a.compare else generate(a.output)
