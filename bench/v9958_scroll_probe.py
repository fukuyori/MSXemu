"""R18 V9958 scroll boundaries, self-authored MIT copyright 2026 fukuyori.

The undefined fine-scroll left gap is excluded unless MSK makes it defined.
Four full output rows retain all horizontal boundaries and page transitions.
"""
import argparse
import json
from pathlib import Path

ROWS=(0,6,100,211)


def cases():
    result=[]
    for mode,colour in ((12,0),(16,0),(20,0),(28,0),(20,8),(28,8),(20,24),(28,24)):
        for two in (0,1):
            for coarse in (0,1,31,32,63):
                for fine in range(8):
                    for mask in (0,2):
                        result.append(dict(mode=mode,control=colour|two|mask,coarse=coarse,fine=fine,scroll=37))
    return result


def generate(out):
    out.mkdir(parents=True,exist_ok=False);root=out.resolve().as_posix();table=cases()
    (out/'cases.json').write_text(json.dumps(table,indent=2)+'\n')
    (out/'seed.bin').write_bytes(bytes(((a*37)^(a>>7)^((a>>15)*61)^((a>>16)*113))&255 for a in range(131072)))
    rom=b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0db99c31440')
    (out/'poll.rom').write_bytes(rom+bytes(32768-len(rom)))
    forth=f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
2 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/poll.rom" LOAD-CART MSX-RESET
: R18-FRAMES 0 ?DO RUN-FRAME LOOP ; 600 R18-FRAMES
: R18-SEED S" {root}/seed.bin" R/O BIN OPEN-FILE THROW >R
 VRAM 131072 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW ;
CREATE R18-ROWS 8192 ALLOT
'''
    # Copy the selected rows; no changes to the running CPU or clock.
    forth+=': R18-CAPTURE\n'+'\n'.join(f'RGB-PICTURE {row*2048} + R18-ROWS {i*2048} + 2048 MOVE' for i,row in enumerate(ROWS))+' ;\n'
    lastmode=None
    for i,c in enumerate(table):
        forth+=f'''{c['mode']//2} 0 V2-REG! 64 1 V2-REG! 127 2 V2-REG! 182 7 V2-REG!
42 8 V2-REG! 128 9 V2-REG! 0 18 V2-REG! {c['scroll']} 23 V2-REG!
{c['control']} 25 V2-REG! {c['coarse']} 26 V2-REG! {c['fine']} 27 V2-REG!
'''
        if c['mode']!=lastmode:forth+='2 R18-FRAMES R18-SEED\n';lastmode=c['mode']
        forth+=f'''3 R18-FRAMES R18-CAPTURE
S" {root}/native-{i}.bin" W/O BIN CREATE-FILE THROW >R
R18-ROWS 8192 R@ WRITE-FILE THROW R> CLOSE-FILE THROW
'''
    (out/'sigma.fs').write_text(forth+'.S BYE\n',encoding='utf-8')
    tcl='''set renderer SDLGL-PP
set throttle off
set minframeskip 0
set maxframeskip 0
set mute on
set save_settings_on_exit off
set save_setup_at_exit_depth none
set r18_root {ROOT}
set r18_cases {CASES}
set r18_id -1
set r18_lastmode -1
set r18_log [open [file join $r18_root progress.tsv] w]
proc r18_next {} {
 incr ::r18_id
 if {$::r18_id == [llength $::r18_cases]} {close $::r18_log;exit}
 lassign [lindex $::r18_cases $::r18_id] mode control coarse fine scroll
 vdpreg 0 [expr {$mode/2}];vdpreg 1 64;vdpreg 2 127;vdpreg 7 182
 vdpreg 8 42;vdpreg 9 128;vdpreg 18 0;vdpreg 23 $scroll
 vdpreg 25 $control;vdpreg 26 $coarse;vdpreg 27 $fine
 if {$mode != $::r18_lastmode} {
  set ::r18_lastmode $mode
  after time 0.04 r18_seed
 } else {r18_wait}
}
proc r18_seed {} {
 set f [open [file join $::r18_root seed.bin] rb];fconfigure $f -translation binary
 debug write_block VRAM 0 [read $f];close $f
 set ::throttle true
 r18_wait
}
proc r18_wait {} {after time 0.05 {after frame {after time 0.0005 r18_capture}}}
proc r18_capture {} {
 screenshot -raw -size 640 [file join $::r18_root reference-$::r18_id.png]
 puts $::r18_log $::r18_id;flush $::r18_log
 after time 0.0001 r18_next
}
after time 10 r18_next
set power on
'''.replace('ROOT',root).replace('CASES',' '.join('{'+f"{c['mode']} {c['control']} {c['coarse']} {c['fine']} {c['scroll']}"+'}' for c in table))
    (out/'reference.tcl').write_text(tcl,encoding='utf-8')


def calibrated_rows(values,c,calibration):
    palette={sum(v<<(16-8*i) for i,v in enumerate(p['native'])):tuple(p['reference']) for p in calibration['palette']}
    grb={sum(v<<(16-8*i) for i,v in enumerate(n)):tuple(r) for n,r in zip(calibration['grb_native'],calibration['grb_reference'])}
    if c['control']&8:
        ni={n*255//31:n for n in range(32)};lut=calibration['calibration']
        converted=b''.join(bytes(lut[k][ni[v>>(16-8*k)&255]] for k in range(3)) for v in values)
    else:
        mapping=grb if c['mode']==28 else palette
        converted=b''.join(bytes(mapping[v]) for v in values)
    skip=0 if c['control']&2 else c['fine']*2
    return b''.join(converted[(y*512+skip)*3:(y+1)*512*3] for y in range(4))


def compare(out,colour):
    from PIL import Image
    import hashlib,struct
    calibration=json.loads((colour/'comparison.json').read_text())
    table=json.loads((out/'cases.json').read_text());origins={};results=[]
    for i,c in enumerate(table):
        key=f"{c['mode']}-{c['control']&24}"
        im=Image.open(out/f'reference-{i}.png').convert('RGB')
        if key not in origins:
            # Independently locate the active area: random non-scrolled data must
            # differ from the vertical border pattern somewhere in every column.
            assert c['fine']==c['coarse']==0 and not c['control']&3
            pixels=im.load()
            xs=[x for x in range(im.width) if any(pixels[x,y]!=pixels[x,0] for y in range(im.height))]
            ys=[y for y in range(im.height) if any(pixels[x,y]!=pixels[x,0] for x in xs)]
            crop=[min(xs),min(ys),max(xs)+1,max(ys)+1]
            assert crop[2]-crop[0]==512 and crop[3]-crop[1]==424,(key,crop)
            origins[key]=crop
        crop=origins[key]
        im=im.crop(tuple(crop)).resize((512,212),Image.Resampling.NEAREST)
        reference=b''.join(im.crop((0,y,512,y+1)).tobytes() for y in ROWS)
        values=struct.unpack('<2048I',(out/f'native-{i}.bin').read_bytes())
        skip=0 if c['control']&2 else c['fine']*2
        actual=calibrated_rows(values,c,calibration)
        expected=b''.join(reference[(y*512+skip)*3:(y+1)*512*3] for y in range(4))
        differences=sum(actual[n:n+3]!=expected[n:n+3] for n in range(0,len(actual),3))
        results.append(dict(id=i,case=c,undefined_left_pixels_skipped=skip,pixel_differences=differences,reference_sha256=hashlib.sha256(expected).hexdigest(),native_sha256=hashlib.sha256(actual).hexdigest()))
    result={'reference_origins':origins,'rows':ROWS,'cases':results,'different_cases':sum(c['pixel_differences']!=0 for c in results)}
    (out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    print('V9958 scroll',len(results),'cases; different:',result['different_cases'])
    if result['different_cases']:print([(c['id'],c['case'],c['pixel_differences']) for c in results if c['pixel_differences']][:20])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--compare',action='store_true');p.add_argument('--colour',type=Path)
    a=p.parse_args();compare(a.output,a.colour) if a.compare else generate(a.output)
