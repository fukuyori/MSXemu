"""R17 sprite fixtures, self-authored, MIT copyright 2026 fukuyori.

Writes controlled logical VRAM between fields; no game or reference source code.
The DI cartridge continuously polls S#2. Status read/clear sequences use I/O.
"""
import argparse
import json
from pathlib import Path

ATTR=0x17600
PAT=0x1c000


def cases(suite='main'):
    result=[]
    def add(name, sprites, **kw):
        result.append(dict(name=name,sprites=sprites,mode=kw.pop('mode',12),**kw))
    # Tuple: Y, X, pattern number, per-row colour/EC/CC/IC byte.
    for mode in (12,16,28):
        for c in range(16):
            add(f'colour-{mode}-{c}',[(39,40,0,c)],mode=mode,r8=40)
    shapes={
        'priority':[(39,40,0,2),(39,44,0,4)],
        'cc-or':[(39,40,0,2),(39,44,0,68)],
        'cc-first':[(39,40,0,66),(39,44,0,4)],
        'cc-chain':[(39,40,0,2),(39,44,0,68),(39,48,0,72)],
        'cc-group':[(39,40,0,2),(39,44,0,4),(39,46,0,72)],
        'cc-invisible-anchor':[(39,40,0,0),(39,44,0,68)],
        'cc-empty-anchor':[(39,40,4,2),(39,44,0,68)],
        'ic-first':[(39,40,0,34),(39,44,0,4)],
        'ic-second':[(39,40,0,2),(39,44,0,36)],
        'hidden-third-collision':[(39,40,0,34),(39,40,0,4),(39,40,0,8)],
        'colour-zero':[(39,40,0,0),(39,44,0,4)],
        'ec-left':[(39,28,0,130),(39,0,0,4)],
        'right-edge':[(39,252,0,2),(39,255,0,4)],
        'terminator':[(216,40,0,2),(39,40,0,4)],
        'overflow':[(39,10+i*20,0,(i%14)+1) for i in range(10)],
        'overflow-cc':[(39,10+i*20,0,66) for i in range(9)],
        'overflow-invisible':[(39,10+i*20,4,0) for i in range(8)]+[(39,40,0,4)],
    }
    for mode in (8,12,16,20,28):
        for name,sp in shapes.items():add(f'{name}-{mode}',sp,mode=mode)
    for scroll in (0,1,130,255):
        for y in (0,208,215,216,217,248,254,255):
            add(f'y-{scroll}-{y}',[(y,40,0,2)],scroll=scroll)
    for size in (64,65,66,67):
        for n in range(4):add(f'size-{size}-pattern-{n}',[(39,40,n,2)],r1=size)
    for low in range(4):add(f'attribute-low-{low}',shapes['priority'],r5=236+low)
    for r8 in (8,40,72,136,10):
        add(f'flags-{r8}',shapes['colour-zero'] if r8==40 else shapes['priority'],r8=r8)
    for scroll in (0,1,130,255):
        for y in (0,208,248,255):
            add(f'collision-scroll-{scroll}-{y}',[(y,40,0,2),(y,44,0,4)],scroll=scroll)
    for r7 in (0,1,200,255):
        for tp in (8,40):
            for col in (0,1):
                add(f'g7-zero-{r7}-{tp}-{col}',[(39,40,0,col)],mode=28,r7=r7,r8=tp)
    if suite=='g5-zero':
        result=[]
        for tp in (8,40):
            for c in range(16):
                add(f'g5-zero-{tp}-{c}',[(39,40,0,c)],mode=16,r7=9,r8=tp,white0=True)
    return result


def fixture(c):
    v=bytearray(131072)
    # Four distinct quadrants in a 16x16 sprite; pattern 4 stays empty.
    v[PAT:PAT+8]=bytes([255])*8
    v[PAT+8:PAT+16]=bytes([240])*8
    v[PAT+16:PAT+24]=bytes([15])*8
    v[PAT+24:PAT+32]=bytes([170])*8
    attr=((c.get('r5',236)&252)<<7)|65536
    for i,(y,x,p,col) in enumerate(c['sprites']):
        v[attr+4*i:attr+4*i+4]=bytes((y,x,p,0))
        v[attr-512+16*i:attr-512+16*i+16]=bytes([col])*16
    v[attr+4*len(c['sprites'])]=216
    return v


def generate(out,suite='main'):
    out.mkdir(parents=True,exist_ok=False)
    root=out.resolve().as_posix()
    table=cases(suite)
    (out/'cases.json').write_text(json.dumps(table,indent=2)+'\n',encoding='utf-8')
    rom=bytearray(b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0af3200c13ea53240c1'))
    loop=0x4000+len(rom)
    rom+=bytes.fromhex('db993a00c1b7ca')+loop.to_bytes(2,'little')
    # Actual Z80 reads: S0 twice (flags clear), XY (S5 last, clears XY), XY again.
    for i,reg in enumerate((0,0,3,4,6,5,3,4,6,5)):
        rom+=bytes((0x3e,reg,0xd3,0x99,0x3e,0x8f,0xd3,0x99,0xdb,0x99,0x32,0x10+i,0xc1))
    rom+=bytes.fromhex('3e02d3993e8fd399af3200c1c3')+loop.to_bytes(2,'little')
    (out/'poll.rom').write_bytes(rom+bytes(32768-len(rom)))
    forth=f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/poll.rom" LOAD-CART MSX-RESET
: FRAMES 0 ?DO RUN-FRAME LOOP ; 600 FRAMES
: R17-BLANK BEGIN VLINE @ ACTIVE-LINES < WHILE
 VSTART @ LINE-TICKS + RUN CYCLES @ DEVICES-TO REPEAT ;
: R17-DUMP {{ addr size name len -- }} name len W/O BIN CREATE-FILE THROW >R
 addr size R@ WRITE-FILE THROW R> CLOSE-FILE THROW ;
CREATE STATUS-BYTES 10 ALLOT
: STATUS-CAPTURE 10 0 DO 49424 I + READ STATUS-BYTES I + C! LOOP ;
'''
    # Only statuses 0,3..6 are compared, since S1/S2 have unrelated timing bits.
    settings=[]
    for i,c in enumerate(table):
        (out/f'seed-{i}.bin').write_bytes(fixture(c))
        regs={0:c['mode']//2,1:c.get('r1',64),2:31,3:0,4:0,5:c.get('r5',236),6:56,7:c.get('r7',1),8:c.get('r8',8),9:128,10:0,11:2,12:0,13:0,18:0,23:c.get('scroll',0),25:0,26:0,27:0}
        settings.append(' '.join(f'{{{k} {v}}}' for k,v in regs.items()))
        forth+='\n'+' '.join(f'{v} {k} V2-REG!' for k,v in regs.items())+'\n2 FRAMES\n'
        if c.get('white0'):forth+='0 16 V2-REG! 119 V2-PALETTE! 7 V2-PALETTE!\n'
        forth+=f'''S" {root}/seed-{i}.bin" R/O BIN OPEN-FILE THROW >R
VRAM 131072 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW
VSTATUS @ 31 AND VSTATUS ! 0 S2-HIT ! 0 S2-X ! 0 S2-Y ! 4 FRAMES
R17-BLANK 1 49408 WRITE 1 FRAMES STATUS-CAPTURE
PICTURE 512 212 * S" {root}/native-{i}.bin" R17-DUMP
STATUS-BYTES 10 S" {root}/native-status-{i}.bin" R17-DUMP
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
set probe_regs {REGS}
set probe_id -1
proc setup_case {} {
 incr ::probe_id
 if {$::probe_id == [llength $::probe_regs]} {exit}
 foreach pair [lindex $::probe_regs $::probe_id] {lassign $pair k v; vdpreg $k $v}
 after time 0.04 seed_case
}
proc seed_case {} {
 set f [open [file join $::probe_root seed-$::probe_id.bin] rb];fconfigure $f -translation binary
 debug write_block VRAM 0 [read $f];close $f
 WHITE0
 vdpreg 15 2
 debug write memory 49408 1
 set ::throttle true
 after time 0.08 wait_capture
}
proc request {} {debug write memory 49408 1;after time 0.001 capture}
proc wait_capture {} {after frame {after time 0.0005 request}}
proc capture {} {
 if {[debug read memory 49408] != 0} {error "Status command was not consumed"}
 set data [debug read_block memory 49424 10]
 set f [open [file join $::probe_root reference-status-$::probe_id.bin] wb];fconfigure $f -translation binary
 puts -nonewline $f $data;close $f
 screenshot -raw -size 640 [file join $::probe_root reference-$::probe_id.png]
 after time 0.0001 setup_case
}
after time 10 setup_case
set power on
'''.replace('ROOT',root).replace('REGS',' '.join('{'+s+'}' for s in settings)).replace('WHITE0','debug write {VDP palette} 0 119;debug write {VDP palette} 1 7' if suite=='g5-zero' else '')
    (out/'reference.tcl').write_text(tcl,encoding='utf-8')


def compare(out):
    from PIL import Image
    table=json.loads((out/'cases.json').read_text())
    palettes={}
    if table[0].get('white0'):
        palettes={int(k):v for k,v in json.loads(Path('tests/sprite-mode2-reference.json').read_text())['palettes'].items()}
    else:
        for mode,start in ((12,0),(28,32)):
            palettes[mode]=[Image.open(out/f'reference-{start+c}.png').convert('RGB').getpixel((144,108)) for c in range(16)]
    fixed=[0,1,12,13,96,97,108,109,157,3,28,31,224,227,252,255]
    result=[]
    for i,c in enumerate(table):
        native=(out/f'native-{i}.bin').read_bytes()
        assert len(native)==512*212
        lut=palettes[12].copy() if c['mode']!=28 else dict(zip(fixed,palettes[28]))
        if c.get('white0'):lut[0]=palettes[12][15]
        expected=b''.join(bytes(lut[v]) for v in native)
        image=Image.open(out/f'reference-{i}.png').convert('RGB').crop((64,28,576,452)).resize((512,212),Image.Resampling.NEAREST)
        ref=image.tobytes()
        diffs=[n//3 for n in range(0,len(ref),3) if ref[n:n+3]!=expected[n:n+3]]
        ns=list((out/f'native-status-{i}.bin').read_bytes())
        rs=list((out/f'reference-status-{i}.bin').read_bytes())
        def normalize(s):
            return [v & (127 if v&64 else 96) if j<2 else v for j,v in enumerate(s)]
        result.append(dict(id=i,name=c['name'],pixel_differences=len(diffs),first_differences=[[v%512,v//512] for v in diffs[:12]],native_status=ns,reference_status=rs,status_equal=normalize(ns)==normalize(rs)))
    (out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    bad=[r for r in result if r['pixel_differences'] or not r['status_equal']]
    print(json.dumps({'cases':len(table),'different':len(bad),'failures':bad},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--compare',action='store_true')
    p.add_argument('--suite',choices=('main','g5-zero'),default='main')
    a=p.parse_args()
    compare(a.output) if a.compare else generate(a.output,a.suite)
