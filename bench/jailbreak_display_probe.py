"""Reproduce R07's exposed asset page; MIT copyright 2026 fukuyori.

Record R#2 for all 212 display lines in 210 fields, using cold guest input.
Run sigma.fs from --source-root. The reference uses the same C-BIOS and ROM.
Game data and captured images stay in the requested output directory only.
"""
import argparse
from collections import Counter
import json
from pathlib import Path


def generate(out, cart, source):
    cart, source = cart.resolve(), source.resolve()
    assert cart.is_file()
    out.mkdir(parents=True, exist_ok=False)
    root = out.resolve().as_posix()
    vdp = (source/'src/v9938.fs').read_text(encoding='utf-8')
    marker = '  VLINE @ TO line'
    assert vdp.count(marker) == 1
    vdp = 'CREATE RASTER-PAGES 44520 ALLOT\n' + vdp.replace(marker, marker + '''
  VFRAMES @ 3630 3840 WITHIN line 212 < AND IF
   2 VR@ RASTER-PAGES VFRAMES @ 3630 - 212 * line + + C! THEN''')
    (out/'probe-v9938.fs').write_text(vdp, encoding='utf-8')
    msx = (source/'src/msx.fs').read_text(encoding='utf-8').replace(
        'INCLUDE src/v9938.fs', f'INCLUDE {root}/probe-v9938.fs')
    (out/'probe-msx.fs').write_text(msx, encoding='utf-8')
    forth = f'''INCLUDE {root}/probe-msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 3 MAPPER ! S" {cart.as_posix()}" LOAD-CART MSX-RESET
: FRAMES 0 ?DO RUN-FRAME LOOP ;
3000 FRAMES 254 KEYROWS 8 + C! 30 FRAMES 255 KEYROWS 8 + C! 600 FRAMES
223 KEYROWS 8 + C! 210 FRAMES
: SAVE-BLOCK {{ a n b m -- }} b m W/O BIN CREATE-FILE THROW >R a n R@ WRITE-FILE THROW R> CLOSE-FILE THROW ;
RASTER-PAGES 44520 S" {root}/native-pages.bin" SAVE-BLOCK
PICTURE 108544 S" {root}/native-picture.bin" SAVE-BLOCK
RGB-PICTURE RGB-PICTURE# S" {root}/native-rgb.bin" SAVE-BLOCK
V2-RGB 2048 S" {root}/native-palette.bin" SAVE-BLOCK
VRAM 131072 S" {root}/native-vram.bin" SAVE-BLOCK
VREG 64 S" {root}/native-regs.bin" SAVE-BLOCK
." Frames: " VFRAMES @ . CR .S BYE
'''
    (out/'sigma.fs').write_text(forth, encoding='utf-8')
    tcl = '''set renderer SDLGL-PP
set throttle off
set minframeskip 0
set maxframeskip 0
set mute on
set save_settings_on_exit off
set save_setup_at_exit_depth none
set probe_frame 0
set probe_last -1
set probe_samples 0
set probe_f [open {ROOT/reference-pages.tsv} w]
for {set row 0} {$row < 16} {incr row} {keymatrixup $row 255}
proc probe_sample {} {
 global probe_last probe_f probe_frame probe_samples
 if {$probe_frame >= 3840} {return}
 set y [machine_info VDP_msx_y_pos]
 set frame [machine_info VDP_frame_count]
 set key [expr {$frame * 212 + $y}]
 if {$y >= 0 && $y < 212 && $key != $probe_last} {
  puts $probe_f "$frame $y [vdpreg 2]"
  set probe_last $key
  incr probe_samples
 }
 after time 0.00001 probe_sample
}
proc probe_tick {} {
 global probe_frame probe_f probe_samples
 incr probe_frame
 if {$probe_frame == 3000} {keymatrixdown 8 1}
 if {$probe_frame == 3030} {keymatrixup 8 1}
 if {$probe_frame == 3630} {keymatrixdown 8 32;probe_sample}
 if {$probe_frame == 3790} {set ::throttle true}
 if {$probe_frame == 3840} {
  puts $probe_f "COUNT $probe_samples"
  close $probe_f
  screenshot -raw -size 640 {ROOT/reference.png}
  exit
 }
 after frame probe_tick
}
after frame probe_tick
set power on
'''.replace('ROOT', root)
    (out/'reference.tcl').write_text(tcl, encoding='utf-8')


def summarize(out):
    native = (out/'native-pages.bin').read_bytes()
    assert len(native) == 210*212 and set(native) <= {31, 63}
    rows = [[native[f*212+y] for y in range(212)] for f in range(210)]
    ref_file = out/'reference-pages.tsv'
    sources = {'native': rows}
    if ref_file.exists():
        frames = {}
        for row in ref_file.read_text().splitlines():
            if row.startswith('COUNT '):
                assert int(row.split()[1]) == 210*212
                continue
            frame, y, page = map(int, row.split())
            assert y not in frames.setdefault(frame, {})
            frames[frame][y] = page
        assert len(frames) == 210 and all(len(f) == 212 for f in frames.values())
        sources['reference'] = [[f[y] for y in range(212)] for f in frames.values()]
    result = {}
    for name, frames in sources.items():
        result[name] = {
            'fields': len(frames),
            'body_fields_with_asset_page': sum(31 in f[32:] for f in frames),
            'body_line_pages': dict(Counter(p for f in frames for p in f[32:])),
            'row_page_counts': [dict(Counter(f[y] for f in frames)) for y in range(212)],
        }
    (out/'summary.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({n: {k:v for k,v in r.items() if k != 'row_page_counts'} for n,r in result.items()}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--cart', type=Path)
    p.add_argument('--source-root', type=Path, default=Path.cwd())
    p.add_argument('--summarize', action='store_true')
    a = p.parse_args()
    if a.summarize:
        summarize(a.output)
    else:
        if a.cart is None:
            p.error('--cart is required when generating')
        generate(a.output, a.cart, a.source_root)
