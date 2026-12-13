"""R16 controlled display fixtures, MIT copyright 2026 fukuyori.

Host writes configure the VDP between fields. A DI CPU ROM polls S#2; no BIOS
interrupt handlers change the display. Reference PNGs include output borders.
"""
import argparse
import json
from pathlib import Path


def generate(out, pal=False):
    out.mkdir(parents=True, exist_ok=False)
    root=out.resolve().as_posix()
    rom=b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0db99c31440')
    (out/'poll.rom').write_bytes(rom+bytes(32768-len(rom)))
    cases=[(0,4),(16,4),(0,4),(1,4),(17,24),(18,44),(33,44),(255,310),(17,15),(17,24)]
    table=[dict(kind='blink',r13=r,frames=n) for r,n in cases]
    table += [dict(kind='eo',r13=0,frames=10),dict(kind='text1',r13=0,frames=3),dict(kind='text',r13=0,frames=3)]
    (out/'cases.json').write_text(json.dumps(table,indent=2)+'\n')
    r9=130 if pal else 128
    forth=f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/poll.rom" LOAD-CART MSX-RESET
: FRAMES 0 ?DO RUN-FRAME LOOP ; 600 FRAMES
VARIABLE ACTIVE-EO
: DISPLAY-IN PORT-READ DUP 2 AND VLINE @ 100 = IF ACTIVE-EO ! ELSE DROP THEN ;
' DISPLAY-IN PORT-IN-XT !
6 0 V2-REG! 64 1 V2-REG! 63 2 V2-REG! 10 8 V2-REG!
{r9} 9 V2-REG! 0 18 V2-REG! 0 23 V2-REG! 0 25 V2-REG! 2 15 V2-REG! 1 7 V2-REG!
3 FRAMES VRAM 32768 34 FILL VRAM 32768 + 32768 102 FILL
: SAMPLE {{ id n -- }} n 0 DO RUN-FRAME
 id . I . VFRAMES @ 1- . PICTURE 100 512 * + 256 + C@ . ACTIVE-EO @ . CR LOOP ;
'''
    for i,c in enumerate(table):
        if c['kind']=='eo':forth+=f'{r9+4} 9 V2-REG!\n'
        if c['kind'] in ('text','text1'):
            forth+=f'''{r9} 9 V2-REG! {4 if c['kind']=='text' else 0} 0 V2-REG! 80 1 V2-REG! 0 2 V2-REG!
4 4 V2-REG! 64 3 V2-REG! 0 10 V2-REG! 241 7 V2-REG! 38 12 V2-REG!
VRAM 131072 ERASE VRAM 8192 + 8 252 FILL VRAM 4096 + 270 255 FILL
'''
        forth+=f"{c['r13']} 13 V2-REG! {i} {c['frames']} SAMPLE\n"
        if c['kind'] in ('text','text1'):
            forth+=f'''S" {root}/native-{c['kind']}.bin" W/O BIN CREATE-FILE THROW >R
PICTURE 100 512 * + 512 R@ WRITE-FILE THROW R> CLOSE-FILE THROW
'''
    forth+='.S BYE\n'
    (out/'sigma.fs').write_text(forth,encoding='utf-8')
    tcl='''set renderer SDLGL-PP
set throttle off
set minframeskip 0
set maxframeskip 0
set mute on
set save_settings_on_exit off
set save_setup_at_exit_depth none
set probe_root {ROOT}
set probe_cases {CASES}
set probe_case -1
set probe_index 0
set probe_ready 0
set probe_active_eo 0
set probe_f [open [file join $probe_root reference.tsv] w]
proc init {} {
 vdpreg 0 6;vdpreg 1 64;vdpreg 2 63;vdpreg 8 10;vdpreg 9 R9
 vdpreg 18 0;vdpreg 23 0;vdpreg 15 2;vdpreg 7 1
 after time 0.05 seed
}
proc seed {} {
 debug write_block VRAM 0 [string repeat "\\x22" 32768]
 debug write_block VRAM 32768 [string repeat "\\x66" 32768]
 set ::throttle true
 after time 0.2 {set ::probe_ready 1}
}
proc start_case {} {
 incr ::probe_case
 set ::probe_index 0
 if {$::probe_case == [llength $::probe_cases]} {close $::probe_f;exit}
 lassign [lindex $::probe_cases $::probe_case] kind r13 frames
 if {$kind eq "eo"} {vdpreg 9 R9EO}
 if {$kind in {text text1}} {
  vdpreg 9 R9;vdpreg 0 [expr {$kind eq "text" ? 4 : 0}];vdpreg 1 80;vdpreg 2 0
  vdpreg 4 4;vdpreg 3 64;vdpreg 10 0;vdpreg 7 241;vdpreg 12 38
  debug write_block VRAM 0 [string repeat "\\x00" 131072]
  debug write_block VRAM 8192 [string repeat "\\xFC" 8]
  debug write_block VRAM 4096 [string repeat "\\xFF" 270]
 }
 vdpreg 13 $r13
}
proc capture {} {
 if {$::probe_ready} {
  if {$::probe_case < 0} {start_case} else {
   set name [format "reference-%02d-%03d.png" $::probe_case $::probe_index]
   screenshot -raw -size 640 [file join $::probe_root $name]
   puts $::probe_f "$::probe_case $::probe_index [machine_info VDP_frame_count] [expr {[reg A] & 2}] $::probe_active_eo"
   incr ::probe_index
   if {$::probe_index == [lindex [lindex $::probe_cases $::probe_case] 2]} {start_case}
  }
 }
}
proc tick {} {after time 0.0005 capture;after frame tick}
proc sample_active {} {
 set y [machine_info VDP_msx_y_pos]
 if {$y >= 100 && $y <= 101} {set ::probe_active_eo [expr {[reg A] & 2}]}
 after time 0.00005 sample_active
}
after time 10 init
after time 10 sample_active
after frame tick
set power on
'''.replace('ROOT',root).replace('CASES',' '.join('{'+f"{c['kind']} {c['r13']} {c['frames']}"+'}' for c in table)).replace('R9EO',str(r9+4)).replace('R9',str(r9))
    (out/'reference.tcl').write_text(tcl,encoding='utf-8')


def compare(out):
    from PIL import Image
    table=json.loads((out/'cases.json').read_text())
    native=[list(map(int,line.split())) for line in (out/'native.tsv').read_text().splitlines() if line.strip()!='<0>']
    reference=[list(map(int,line.split())) for line in (out/'reference.tsv').read_text().splitlines()]
    assert len(native)==len(reference)==sum(c['frames'] for c in table)
    result=[]
    for i,c in enumerate(table):
        ns=[r[3] for r in native if r[0]==i];colors=[];bounds=[]
        for j in range(c['frames']):
            im=Image.open(out/f'reference-{i:02d}-{j:03d}.png').convert('RGB')
            row=[im.getpixel((x,240)) for x in range(im.width)]
            foreground=[x for x,rgb in enumerate(row) if max(rgb)>80]
            bounds.append([min(foreground),max(foreground)] if foreground else [])
            r,g,b=row[320]
            colors.append(0 if max(r,g,b)<80 else 2 if g>r*1.5 else 6 if r>g*1.5 else 15)
        result.append({'case':c,'native':ns,'reference':colors,'reference_bounds':bounds,
                       'native_active_eo':[r[4] for r in native if r[0]==i],
                       'reference_active_eo':[r[4] if len(r)>4 else None for r in reference if r[0]==i]})
    b=(out/'native-text.bin').read_bytes();xs=[i for i,v in enumerate(b) if v==15]
    text={'native_bounds':[min(xs),max(xs)],'reference_bounds':result[-1]['reference_bounds'][-1],
          'reference_graphics_bounds':result[0]['reference_bounds'][-1]}
    (out/'comparison.json').write_text(json.dumps({'sequences':result,'text_position':text},indent=2)+'\n')
    print(json.dumps({'runs':[(c['case'],runs(c['native']),runs(c['reference'])) for c in result], 'text_position':text},indent=2))


def runs(values):
    result=[]
    for v in values:
        if result and result[-1][0]==v:result[-1][1]+=1
        else:result.append([v,1])
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--pal',action='store_true');p.add_argument('--compare',action='store_true');a=p.parse_args()
    compare(a.output) if a.compare else generate(a.output,a.pal)
