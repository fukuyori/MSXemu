"""R18 independent V9958 colour fixtures, MIT copyright 2026 fukuyori.

Calibrates the reference's 32 DAC levels without assuming its display gamma.
Then enumerates every Y/J/K tuple. No reference implementation is copied.
"""
import argparse
import json
from pathlib import Path

PIXELS=256*212


def group(ys,j,k):
    j&=63;k&=63
    return bytes((y<<3)|chroma for y,chroma in zip(ys,(k&7,k>>3,j&7,j>>3)))


def generate(out):
    out.mkdir(parents=True,exist_ok=False);root=out.resolve().as_posix()
    rom=b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0db99c31440')
    (out/'poll.rom').write_bytes(rom+bytes(32768-len(rom)))
    calibration=bytearray()
    for component in range(3):
        for n in range(32):
            if component==0:y,j,k=0,n,0
            elif component==1:y,j,k=0,0,n
            else:y,j,k=n//2,-(n//2),-(n//2)-4*(n%2)
            calibration+=group([y]*4,j,k)
    full=b''.join(group(range(y,y+4),j,k) for j in range(64) for k in range(64) for y in range(0,32,4))
    assert len(full)==131072
    palette=b''.join(bytes([(c<<4)|8|(d&7)])*4 for c in range(16) for d in range(4))
    table=[dict(kind='calibration',control=8,data=calibration),dict(kind='palette',control=24,data=palette)]
    for kind,control in (('yjk',8),('yae',24)):
        for page,start in enumerate(range(0,len(full),PIXELS)):
            table.append(dict(kind=kind,control=control,page=page,data=full[start:start+PIXELS]))
    table.append(dict(kind='grb',control=0,data=bytes(range(256))))
    forth=f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
2 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/poll.rom" LOAD-CART MSX-RESET
: R18-FRAMES 0 ?DO RUN-FRAME LOOP ; 600 R18-FRAMES
'''
    for i,c in enumerate(table):
        (out/f'seed-{i}.bin').write_bytes(bytes(c['data'])+bytes(131072-len(c['data'])))
        forth+=f'''14 0 V2-REG! 64 1 V2-REG! 31 2 V2-REG! 6 7 V2-REG!
42 8 V2-REG! 128 9 V2-REG! 0 18 V2-REG! 0 23 V2-REG!
{c['control']} 25 V2-REG! 0 26 V2-REG! 0 27 V2-REG! 2 R18-FRAMES
S" {root}/seed-{i}.bin" R/O BIN OPEN-FILE THROW >R
VRAM 131072 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW 4 R18-FRAMES
S" {root}/native-{i}.bin" W/O BIN CREATE-FILE THROW >R
RGB-PICTURE RGB-PICTURE# R@ WRITE-FILE THROW R> CLOSE-FILE THROW
'''
    (out/'sigma.fs').write_text(forth+'.S BYE\n',encoding='utf-8')
    (out/'cases.json').write_text(json.dumps([{k:v for k,v in c.items() if k!='data'} for c in table],indent=2)+'\n')
    tcl='''set renderer SDLGL-PP
set throttle off
set minframeskip 0
set maxframeskip 0
set mute on
set save_settings_on_exit off
set save_setup_at_exit_depth none
set root {ROOT}
set controls {CONTROLS}
set id -1
proc next_case {} {
 incr ::id
 if {$::id == [llength $::controls]} {exit}
 vdpreg 0 14;vdpreg 1 64;vdpreg 2 31;vdpreg 7 6;vdpreg 8 42
 vdpreg 9 128;vdpreg 18 0;vdpreg 23 0;vdpreg 25 [lindex $::controls $::id];vdpreg 26 0;vdpreg 27 0
 after time 0.04 seed
}
proc seed {} {
 set f [open [file join $::root seed-$::id.bin] rb];fconfigure $f -translation binary
 debug write_block VRAM 0 [read $f];close $f
 set ::throttle true
 after time 0.08 {after frame {after time 0.0005 capture}}
}
proc capture {} {
 screenshot -raw -size 640 [file join $::root reference-$::id.png]
 after time 0.0001 next_case
}
after time 10 next_case
set power on
'''.replace('ROOT',root).replace('CONTROLS',' '.join(str(c['control']) for c in table))
    (out/'reference.tcl').write_text(tcl,encoding='utf-8')


def compare(out):
    from PIL import Image
    import struct
    def reference(i):
        # The reference delays YJK/YAE output by four 256-mode dots. Ordinary
        # GRAPHIC7 starts at x=64. Compare the actual active payload of each mode.
        left=64 if i==8 else 72
        im=Image.open(out/f'reference-{i}.png').convert('RGB').crop((left,28,left+512,452)).resize((256,212),Image.Resampling.NEAREST)
        return list(zip(*[iter(im.tobytes())]*3))
    def native(i):
        data=struct.unpack('<108544I',(out/f'native-{i}.bin').read_bytes())
        assert data[::2]==data[1::2]
        return [(v>>16&255,v>>8&255,v&255) for v in data[::2]]
    cal=reference(0);ncal=native(0)
    lut=[[cal[c*128+n*4][c] for n in range(32)] for c in range(3)]
    assert all(len(set(row))==32 for row in lut)
    for c in range(3):
        for n in range(32):
            assert ncal[c*128+n*4][c]==n*255//31
            assert all(cal[c*128+n*4][k]==0 for k in range(3) if k!=c)
    ni={n*255//31:n for n in range(32)}
    result=[]
    for kind,start in [('yjk',2),('yae',5)]:
        a=sum([native(i) for i in range(start,start+3)],[])[:131072]
        b=sum([reference(i) for i in range(start,start+3)],[])[:131072]
        translated=[tuple(lut[c][ni[v]] for c,v in enumerate(rgb)) for rgb in a]
        bad=[i for i,(x,y) in enumerate(zip(translated,b)) if x!=y]
        result.append(dict(kind=kind,pixels=131072,differences=len(bad),first_differences=bad[:20]))
    palette=[]
    na,ra=native(1),reference(1)
    for c in range(16):
        n=na[c*16];r=ra[c*16];mapped=tuple(lut[k][ni[v]] for k,v in enumerate(n))
        palette.append(dict(index=c,native=n,reference=r,mapped=mapped,equal=mapped==r))
    data={'calibration':lut,'results':result,'palette':palette,'grb_native':native(8)[:256],'grb_reference':reference(8)[:256],'raw_active_crops':{'yjk_yae':[72,28,584,452],'grb':[64,28,576,452]}}
    (out/'comparison.json').write_text(json.dumps(data,indent=2)+'\n')
    assert all(c['differences']==0 for c in result) and all(c['equal'] for c in palette)
    print('V9958: all 131072 YJK tuples and 131072 mixed YAE samples match; all 16 palette colours match calibrated levels')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--compare',action='store_true');a=p.parse_args()
    (compare if a.compare else generate)(a.output)
