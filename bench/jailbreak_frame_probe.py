"""Generate R07 frame-switch diagnostics (MIT, 2026 fukuyori).

Requires a local Jailbreak Konami ROM. PAL follows the product's R#9 timing;
the NTSC counterfactual masks *NT on register writes. No game data is copied.
"""
import argparse
import json
from collections import Counter
from pathlib import Path


def generate(out, cart):
    cart = cart.resolve()
    if not cart.is_file():
        raise ValueError('cartridge does not exist')
    root = out.resolve().as_posix()
    rom = cart.as_posix()
    if any(c in root + rom for c in '{}"\n\r'):
        raise ValueError('paths must not contain braces, quotes or line breaks')
    out.mkdir(parents=True, exist_ok=False)
    msx = Path('src/msx.fs').read_text(encoding='utf-8')
    vdp = Path('src/v9938.fs').read_text(encoding='utf-8')
    assert vdp.count('  VLINE @ TO line') == 1
    vdp = ('CREATE BODY-PAGES 210 ALLOT CREATE BODY-SCROLLS 210 ALLOT\n' + vdp).replace(
        '  VLINE @ TO line',
        '''  VLINE @ TO line
  line 100 = VFRAMES @ 3630 3840 WITHIN AND IF
   2 VR@ BODY-PAGES VFRAMES @ 3630 - + C!
   23 VR@ BODY-SCROLLS VFRAMES @ 3630 - + C!
  THEN''')
    (out / 'probe-v9938.fs').write_text(vdp, encoding='utf-8')
    marker = ' CMD-UPDATE reg 47 >= IF EXIT THEN value reg VREG + C!'
    assert vdp.count(marker) == 1
    forced = vdp.replace(marker, ' reg 9 = IF value 2 INVERT AND TO value THEN\n'+marker)
    (out / 'ntsc-v9938.fs').write_text(forced, encoding='utf-8')
    for mode, vdp_name in [('ntsc', 'ntsc-v9938.fs'), ('pal', 'probe-v9938.fs')]:
        (out / f'{mode}-msx.fs').write_text(
            msx.replace('INCLUDE src/v9938.fs', f'INCLUDE {root}/{vdp_name}'), encoding='utf-8')
    forth = '''INCLUDE INCLUDEPATH
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! 0 REGION ! LOAD-CBIOS 3 MAPPER ! S" ROMPATH" LOAD-CART MSX-RESET
CREATE SWITCHES 210 ALLOT VARIABLE FOUND VARIABLE COUNTED
: TRACE-OUT { value port | reg data -- }
 -1 TO reg value TO data
 port 255 AND 153 = VLATCH @ 0<> AND value 128 AND 0<> AND IF
  value 63 AND TO reg VFIRST @ TO data THEN
 port 255 AND 155 = IF 17 VR@ 63 AND TO reg THEN
 value port PORT-WRITE
 reg 2 = data 63 = AND VLINE @ ACTIVE-LINES < AND IF 1 FOUND ! THEN ;
' TRACE-OUT PORT-OUT-XT !
: FRAMES 0 ?DO 0 FOUND ! RUN-FRAME
 VFRAMES @ 3631 3841 WITHIN IF
  FOUND @ SWITCHES COUNTED @ + C! 1 COUNTED +!
 THEN LOOP ;
255 KEYROWS 8 + C! 3000 FRAMES
254 KEYROWS 8 + C! 30 FRAMES
255 KEYROWS 8 + C! 600 FRAMES
223 KEYROWS 8 + C! 210 FRAMES
: SAVE-BLOCK { a n b m -- }
 b m W/O BIN CREATE-FILE THROW >R a n R@ WRITE-FILE THROW R> CLOSE-FILE THROW ;
SWITCHES 210 S" ROOT/native-MODE-switches.bin" SAVE-BLOCK
BODY-PAGES 210 S" ROOT/native-MODE-body-pages.bin" SAVE-BLOCK
BODY-SCROLLS 210 S" ROOT/native-MODE-body-scrolls.bin" SAVE-BLOCK
PICTURE 108544 S" ROOT/native-MODE-picture.bin" SAVE-BLOCK
V2-RGB 2048 S" ROOT/native-MODE-palette.bin" SAVE-BLOCK
." Frames: " VFRAMES @ . ." Recorded: " COUNTED @ . CR .S BYE
'''.replace('ROMPATH', rom).replace('ROOT', root)
    tcl = '''set renderer SDLGL-PP
set throttle off
set minframeskip 0
set maxframeskip 0
set mute on
set save_settings_on_exit off
set save_setup_at_exit_depth none
set frame 0
set phase 0
set first 0
set found 0
set lastbody -1
set f [open {ROOT/reference-MODE-switches.tsv} w]
set bodyf [open {ROOT/reference-MODE-body.tsv} w]
for {set r 0} {$r < 16} {incr r} {keymatrixup $r 255}
proc wr {} {
 global phase first found
 set value $::wp_last_value
 if {$phase} {
  if {($value & 128) && ($value & 63) == 2 && $first == 63 && [machine_info VDP_msx_y_pos] < 212} {set found 1}
  set phase 0
 } else {set first $value; set phase 1}
}
proc rd {} {global phase; set phase 0}
proc samplebody {} {
 global lastbody bodyf
 set y [machine_info VDP_msx_y_pos]
 set field [machine_info VDP_frame_count]
 if {$y >= 100 && $y <= 102 && $field != $lastbody} {
  puts $bodyf "$field [vdpreg 2] [vdpreg 23]"
  set lastbody $field
 }
 after time 0.00004 samplebody
}
debug watchpoint create -type write_io -address 153 -command wr
debug watchpoint create -type read_io -address 153 -command rd
proc tick {} {
 global frame found f bodyf
 incr frame
 if {$frame >= 3631 && $frame <= 3840} {puts $f "$frame $found [vdpreg 9] [machine_info time]"}
 set found 0
 FORCE_NTSC
 if {$frame == 3000} {keymatrixdown 8 1}
 if {$frame == 3030} {keymatrixup 8 1}
 if {$frame == 3630} {keymatrixdown 8 32}
 if {$frame == 3630} {samplebody}
 if {$frame == 3790} {set ::throttle true}
 if {$frame == 3840} {
  close $f
  close $bodyf
  screenshot -raw -size 640 {ROOT/reference-MODE.png}
  exit
 }
 after frame tick
}
after frame tick
set power on
'''.replace('ROOT', root)
    for mode in ['ntsc', 'pal']:
        include = f'{root}/{mode}-msx.fs'
        (out / f'native-{mode}.fs').write_text(
            forth.replace('INCLUDEPATH', include).replace('MODE', mode), encoding='utf-8')
        force = 'vdpreg 9 [expr {[vdpreg 9] & ~2}]' if mode == 'ntsc' else ''
        (out / f'reference-{mode}.tcl').write_text(
            tcl.replace('MODE', mode).replace('FORCE_NTSC', force), encoding='utf-8')


def compare(out):
    results = {}
    for mode in ['ntsc', 'pal']:
        native = (out / f'native-{mode}-body-pages.bin').read_bytes()
        rows = [list(map(int, line.split())) for line in
                (out / f'reference-{mode}-body.tsv').read_text().splitlines()]
        assert len(native) == 210 and len(rows) == 210, mode
        assert all(len(row) == 3 for row in rows), mode
        reference = [row[1] for row in rows]
        assert set(native) <= {31, 63} and set(reference) <= {31, 63}, mode
        results[mode] = {'native': dict(Counter(native)),
                         'reference': dict(Counter(reference))}
        if mode == 'pal':
            assert native == bytes([63]) * 210 and reference == [63] * 210
        else:
            assert 31 in native and 31 in reference
    (out / 'comparison.json').write_text(json.dumps(results, indent=2) + '\n',
                                        encoding='utf-8')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cart', type=Path, help='required when generating')
    parser.add_argument('--compare', action='store_true', help='compare existing output files')
    args = parser.parse_args()
    if args.compare:
        compare(args.output)
    else:
        if args.cart is None:
            parser.error('--cart is required when generating')
        generate(args.output, args.cart)
