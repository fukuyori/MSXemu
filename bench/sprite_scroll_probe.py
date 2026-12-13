"""Generate an MIT-licensed sprite-mode-2 vertical-scroll probe (2026 fukuyori).

No game data. Generates a waiting ROM, Sigma row masks and reference screenshots.
Use the same MSX2 C-BIOS machine for both runners. Output must be new.
"""
import argparse
import json
from pathlib import Path

SCROLLS = (0, 1, 130, 255)
YS = (0, 1, 208, 215, 216, 217, 248, 254, 255)


def generate(out):
    out.mkdir(parents=True, exist_ok=False)
    root = out.resolve().as_posix()
    code = bytearray()
    def emit(*values):
        code.extend(values)
    def reg(index, value):
        emit(0x3e, value, 0xd3, 0x99, 0x3e, 0x80 + index, 0xd3, 0x99)
    def address(value):
        reg(14, value >> 14)
        emit(0x3e, value & 255, 0xd3, 0x99,
             0x3e, 0x40 | ((value >> 8) & 63), 0xd3, 0x99)
    emit(0xf3, 0x31, 0, 0xf0)
    reg(1, 0)
    reg(0, 6)
    reg(14, 0)
    address(0)
    emit(0x01, 0, 0x80)  # clear 32 KiB (also covers all sprite tables)
    clear = 0x4010 + len(code)
    emit(0xaf, 0xd3, 0x98, 0x0b, 0x78, 0xb1, 0xc2, clear & 255, clear >> 8)
    for dest, count, value in [(29696, 16, 15), (30720, 8, 255)]:
        address(dest)
        emit(0x06, count, 0x3e, value, 0xd3, 0x98, 0x10, 0xfc)
    address(30208)
    for value in [255, 40, 0, 0, 216]:
        emit(0x3e, value, 0xd3, 0x98)
    for index, value in [(0, 6), (2, 31), (5, 239), (6, 15),
                         (7, 1), (8, 8), (9, 128), (11, 0), (23, 0), (1, 64)]:
        reg(index, value)
    emit(0x3e, 165, 0x32, 0x10, 0xc1)
    loop = 0x4010 + len(code)
    emit(0x3a, 0, 0xc1, 0xb7, 0x28, 0xfa)
    emit(0x3a, 1, 0xc1, 0xd3, 0x99, 0x3e, 0x97, 0xd3, 0x99)
    address(30208)
    emit(0x3a, 2, 0xc1, 0xd3, 0x98, 0xaf, 0x32, 0, 0xc1,
         0xc3, loop & 255, loop >> 8)
    rom = b'AB\x10\x40' + bytes(12) + code
    (out / 'idle.rom').write_bytes(rom + bytes(32768 - len(rom)))
    forth = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! 0 REGION ! LOAD-CBIOS 0 MAPPER !
S" {root}/idle.rom" LOAD-CART MSX-RESET
: BOOT 600 0 DO RUN-FRAME LOOP ; BOOT
: SP-CHECK 49424 READ 165 <> IF ." ROM not started" CR -1 THROW THEN ; SP-CHECK
CREATE SP-ROWS 212 ALLOT
: SP-SETUP {{ scroll sy -- }}
 scroll 49409 WRITE sy 49410 WRITE 1 49408 WRITE
 4 0 DO RUN-FRAME LOOP
 49408 READ 0<> IF ." Guest command not consumed" CR -1 THROW THEN ;
: SP-MASK
 212 0 DO FALSE 16 0 DO PICTURE J 512 * I + 80 + + C@ 15 = OR LOOP
  1 AND SP-ROWS I + C! LOOP ;
: SP-DUMP {{ a n -- }}
 a n W/O BIN CREATE-FILE THROW >R SP-ROWS 212 R@ WRITE-FILE THROW R> CLOSE-FILE THROW ;
'''
    for scroll in SCROLLS:
        for sy in YS:
            forth += (f'{scroll} {sy} SP-SETUP SP-MASK '
                      f'S" {root}/sigma-{scroll}-{sy}.bin" SP-DUMP\n')
    forth += '." Sprite cases: 36 DONE" CR .S BYE\n'
    (out / 'sigma.fs').write_text(forth, encoding='utf-8')
    cases = ' '.join(f'{{{s} {y}}}' for s in SCROLLS for y in YS)
    tcl = '''set renderer SDLGL-PP
set throttle off
set minframeskip 0
set maxframeskip 0
set mute on
set save_settings_on_exit off
set save_setup_at_exit_depth none
set cases {CASES}
proc nextcase {} {
 global cases scroll sy
 set ::throttle true
 if {[llength $cases] == 0} {exit}
 if {[debug read memory 49424] != 165} {error "Probe cartridge not started"}
 lassign [lindex $cases 0] scroll sy
 set cases [lrange $cases 1 end]
 debug write memory 49409 $scroll
 debug write memory 49410 $sy
 debug write memory 49408 1
 after time 0.12 capture
}
proc capture {} {
 global scroll sy
 if {[debug read memory 49408] != 0} {error "Guest command not consumed"}
 screenshot -raw -size 320 "ROOT/reference-$scroll-$sy.png"
 after time 0.001 nextcase
}
after time 10 nextcase
set power on
'''.replace('ROOT', root).replace('CASES', cases)
    (out / 'reference.tcl').write_text(tcl, encoding='utf-8')


def compare(out):
    from PIL import Image
    results = []
    for scroll in SCROLLS:
        for sy in YS:
            name = f'{scroll}-{sy}'
            data = (out / f'sigma-{name}.bin').read_bytes()
            assert len(data) == 212 and set(data) <= {0, 1}, name
            image = Image.open(out / f'reference-{name}.png').convert('RGB')
            assert image.size == (320, 240), name
            # Raw 320x240 has 14 border lines around the 212-line active area.
            # Sprite x=40..47 corresponds to raw screenshot x=72..79.
            expected = bytes(int(any(min(image.getpixel((x, y + 14))) > 240
                                     for x in range(72, 80))) for y in range(212))
            passed = data == expected
            results.append({'scroll': scroll, 'sprite_y': sy, 'equal': passed,
                            'sigma_rows': [i for i, b in enumerate(data) if b],
                            'reference_rows': [i for i, b in enumerate(expected) if b]})
    (out / 'comparison.json').write_text(json.dumps(results, indent=2) + '\n',
                                        encoding='utf-8')
    failures = [r for r in results if not r['equal']]
    assert not failures, failures
    print('Sprite scroll comparison: 36/36 PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compare', action='store_true',
                        help='compare existing Sigma masks and reference PNGs (requires Pillow)')
    args = parser.parse_args()
    (compare if args.compare else generate)(args.output)
