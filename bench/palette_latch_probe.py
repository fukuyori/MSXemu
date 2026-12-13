"""CPU palette/control interleaving probe, MIT copyright 2026 fukuyori.

Observe independent VDP palette/register state after ten self-authored cases.
The reference machine uses the same bundled C-BIOS and the generated ROM.
No implementation from the reference emulator is included here.
"""
import argparse
import json
from pathlib import Path


def output(port, value):
    return bytes([0x3E, value, 0xD3, port])


def register(number, value):
    return output(0x99, value) + output(0x99, 0x80+number)


def read(port):
    return bytes([0xDB, port])


def generate(out):
    out.mkdir(parents=True, exist_ok=False)
    root = out.resolve().as_posix()
    if any(c in root for c in '{}"\n\r'):
        raise ValueError('output path contains a quoting delimiter')
    first, second = output(0x9A, 0x52), output(0x9A, 6)
    cases = [
        ('base', first+second),
        ('status', first+read(0x99)+second),
        ('control-write', first+register(7, 0x11)+second),
        ('control-first', first+output(0x99, 0x11)+second+output(0x99, 0x87)),
        ('vram-write', first+output(0x98, 0x11)+second),
        ('vram-read', first+read(0x98)+second),
        ('indirect-write', register(17, 0x87)+first+output(0x9B, 0x11)+second),
        ('reg16-reset', first+register(16, 3)+second+output(0x9A, 5)),
        ('indirect16-reset', register(17, 0x90)+first+output(0x9B, 3)+second+output(0x9A, 5)),
        ('palette-in-control', output(0x99, 0x11)+first+second+output(0x99, 0x87)),
    ]
    rom = bytearray(b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0'))
    ends = []
    for i, (_, case) in enumerate(cases):
        init = read(0x99)+register(16, 0)+output(0x9A, 0)*32+register(7, 0)+register(16, 3)
        rom += init+case+bytes([0x3E, i, 0x32, 0x00, 0xC1])
        ends.append(0x4000+len(rom))
        # These cases deliberately leave a final first byte pending. Finish it
        # after capture so the next case starts with a known palette phase.
        if i in (7, 8):
            rom += output(0x9A, 0)
    rom += bytes.fromhex('3ea53201c176')
    assert len(rom) < 32768
    rom += bytes(32768-len(rom))
    (out/'probe.rom').write_bytes(rom)
    (out/'cases.json').write_text(json.dumps([n for n, _ in cases], indent=2)+'\n')
    forth = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/probe.rom" LOAD-CART MSX-RESET
CREATE LATCH-ROWS 340 ALLOT VARIABLE LATCH-COUNT
CREATE LATCH-ENDS {' '.join(str(x)+' ,' for x in ends)}
: LATCH-CAPTURE {{ value address -- }}
 value address MM-WRITE
 address $C100 = value 0 10 WITHIN AND IF
  R.PC @ LATCH-ENDS value CELLS + @ = IF
   PALREG LATCH-ROWS value 34 * + 32 MOVE
   7 VR@ LATCH-ROWS value 34 * 32 + + C!
   16 VR@ LATCH-ROWS value 34 * 33 + + C! 1 LATCH-COUNT +!
  THEN
 THEN ;
: LATCH-STARTED? R.PC @ 16400 = 16400 READ 243 = AND 16401 READ 49 = AND ;
: LATCH-BOOT BEGIN LATCH-STARTED? 0= WHILE
 CYCLES @ CPU-HZ 10 * > IF -1 THROW THEN
 CYCLES @ 1+ RUN CYCLES @ DEVICES-TO REPEAT ; LATCH-BOOT
\\ Execute the ROM's DI before exposing its mailbox through the I/O hook.
CYCLES @ 1+ RUN CYCLES @ DEVICES-TO
193 1 MAP-IO ' LATCH-CAPTURE IO-WRITE-XT !
: LATCH-FRAMES 600 0 DO RUN-FRAME LOOP ; LATCH-FRAMES
: LATCH-DONE LATCH-COUNT @ 10 <> 49409 READ 165 <> OR IF -1 THROW THEN ; LATCH-DONE
." Rows: " LATCH-COUNT @ . CR
S" {root}/native.bin" W/O BIN CREATE-FILE THROW >R
LATCH-ROWS 340 R@ WRITE-FILE THROW R> CLOSE-FILE THROW .S BYE
'''
    (out/'sigma.fs').write_text(forth, encoding='utf-8')
    tcl = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
set probe_count 0
set probe_f [open {ROOT/reference.bin} wb]
fconfigure $probe_f -translation binary
proc probe_capture {} {
 global probe_f probe_count
 if {[reg PC] >= 16400 && [reg PC] < 20000} {
  puts -nonewline $probe_f [debug read_block {VDP palette} 0 32]
  puts -nonewline $probe_f [binary format cc [vdpreg 7] [vdpreg 16]]
  incr probe_count
 }
}
proc probe_done {} {
 global probe_f probe_count
 close $probe_f
 set f [open {ROOT/reference-done.txt} w]
 puts $f "$probe_count [debug read memory 49409]"
 close $f;exit
}
debug watchpoint create -type write_mem -address 49408 -command probe_capture
after time 10 probe_done
set power on
'''.replace('ROOT', root)
    (out/'reference.tcl').write_text(tcl, encoding='utf-8')


def compare(out):
    names = json.loads((out/'cases.json').read_text())
    a, b = (out/'native.bin').read_bytes(), (out/'reference.bin').read_bytes()
    assert len(a) == len(b) == 34*len(names)
    assert (out/'reference-done.txt').read_text().strip() == '10 165'
    results = []
    for i, name in enumerate(names):
        left, right = a[i*34:(i+1)*34], b[i*34:(i+1)*34]
        results.append({'case': name, 'equal': left == right,
                        'native': left.hex(), 'reference': right.hex()})
    (out/'comparison.json').write_text(json.dumps(results, indent=2)+'\n')
    print(json.dumps({'cases': len(results), 'equal': sum(r['equal'] for r in results),
                      'different': [r['case'] for r in results if not r['equal']]}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--compare', action='store_true')
    a = p.parse_args()
    compare(a.output) if a.compare else generate(a.output)
