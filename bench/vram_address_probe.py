"""R14 self-authored cross-mode CPU VRAM addressing probe (MIT, 2026 fukuyori).

The reference is cold-booted with the same ROM/C-BIOS. Sigma states are not sent
to the reference. A native G7 state is retained for snapshot compatibility checks.
"""
import argparse
import json
from pathlib import Path


def output(port, value):
    return bytes([0x3E, value, 0xD3, port])


def register(number, value):
    return output(0x99, value)+output(0x99, 0x80+number)


def address(value, write=False):
    return register(14, value >> 14)+output(0x99, value & 255)+output(0x99, (value >> 8 & 63) | (64 if write else 0))


def mode(r0):
    # Wait longer than a scanline after changing mode before touching data.
    return register(0, r0)+bytes.fromhex('06ff10fe')


def generate(out):
    out.mkdir(parents=True, exist_ok=False)
    root = out.resolve().as_posix()
    rom = bytearray(b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0'))
    rom += register(1, 0)+register(9, 128)+mode(6)
    seeds = [(0, 17), (1, 34), (0x8000, 51), (0x8001, 68),
             (0x10000, 85), (0x10001, 102), (0x18000, 119), (0x18001, 136),
             (8, 225), (0x10008, 226)]
    for a, v in seeds:
        rom += address(a, True)+output(0x98, v)
    index = 0
    logical = [0, 1, 2, 3, 0x10000, 0x10001, 0x10002, 0x10003]
    for r0, addresses in [(6, [a for a, _ in seeds[:8]]), (10, logical),
                          (14, logical), (6, [a for a, _ in seeds[:8]])]:
        rom += mode(r0)
        for a in addresses:
            rom += address(a)+bytes([0xDB, 0x98, 0x32, index, 0xC1])
            index += 1
    rom += mode(14)+address(16, True)+output(0x98, 153)+address(17, True)+output(0x98, 170)+mode(6)
    for a in (8, 0x10008):
        rom += address(a)+bytes([0xDB, 0x98, 0x32, index, 0xC1])
        index += 1
    rom += bytes.fromhex('3ea53240c176')
    assert index == 34 and len(rom) < 32768
    (out/'probe.rom').write_bytes(rom+bytes(32768-len(rom)))
    forth = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/probe.rom" LOAD-CART MSX-RESET
: ADDR-FRAMES 600 0 DO RUN-FRAME LOOP ; ADDR-FRAMES
: ADDR-DONE $C140 READ 165 <> IF -1 THROW THEN ; ADDR-DONE
CREATE ADDR-RESULT 34 ALLOT
: ADDR-CAPTURE 34 0 DO $C100 I + READ ADDR-RESULT I + C! LOOP ; ADDR-CAPTURE
S" {root}/native.bin" W/O BIN CREATE-FILE THROW >R ADDR-RESULT 34 R@ WRITE-FILE THROW R> CLOSE-FILE THROW
S" {root}/native-vram.bin" W/O BIN CREATE-FILE THROW >R VRAM 131072 R@ WRITE-FILE THROW R> CLOSE-FILE THROW
14 0 V2-REG! S" {root}/native-g7.mss" MSX-SAVE
." Done: " $C140 READ . CR .S BYE
'''
    (out/'sigma.fs').write_text(forth, encoding='utf-8')
    tcl = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
proc done {} {
 set f [open {ROOT/reference.bin} wb];fconfigure $f -translation binary
 puts -nonewline $f [debug read_block memory 49408 34];close $f
 set f [open {ROOT/reference-done.txt} w];puts $f [debug read memory 49472];close $f;exit
}
after time 10 done
set power on
'''.replace('ROOT', root)
    (out/'reference.tcl').write_text(tcl, encoding='utf-8')


def compare(out):
    a, b = (out/'native.bin').read_bytes(), (out/'reference.bin').read_bytes()
    assert len(a) == len(b) == 34 and (out/'reference-done.txt').read_text().strip() == '165'
    expected = bytes([17, 34, 51, 68, 85, 102, 119, 136]
                     + [17, 85, 34, 102, 51, 119, 68, 136]*2
                     + [17, 34, 51, 68, 85, 102, 119, 136] + [153, 170])
    assert b == expected
    names = [('G4 seed read', 0, 8), ('G6 read', 8, 16), ('G7 read', 16, 24),
             ('G4 return read', 24, 32), ('G7 write then G4 read', 32, 34)]
    result = [{'case': name, 'native': list(a[lo:hi]), 'reference': list(b[lo:hi]),
               'different_bytes': sum(x != y for x, y in zip(a[lo:hi], b[lo:hi]))}
              for name, lo, hi in names]
    (out/'comparison.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--compare', action='store_true')
    a = p.parse_args()
    compare(a.output) if a.compare else generate(a.output)
