"""R15 authored CPU command probes, MIT copyright 2026 fukuyori.

The host supplies identical logical VRAM fixtures at OUT 2Eh and captures at
OUT 2Fh. Commands, status reads and transfer handshakes run on the Z80.
Reference debug VRAM uses the CPU logical view after the mode has settled.
"""
import argparse
import json
from pathlib import Path
import random
import struct


def output(port, value):
    return bytes([0x3E, value, 0xD3, port])


def register(number, value):
    return output(0x99, value)+output(0x99, 0x80+number)


def cases(suite='main'):
    result = []
    for mode, width, bits in ((12, 256, 4), (16, 512, 2), (20, 512, 4), (28, 256, 8)):
        tests = [
            ('point', 4, dict(sx=13, sy=3)), ('pset', 5, {}),
            ('search-equal', 6, dict(seed='found')),
            ('search-unequal', 6, dict(seed='unequal', color=0, arg=2)),
            ('search-right-miss', 6, dict(seed='zero', sx=width-2)),
            ('search-left-miss', 6, dict(seed='zero', sx=1, arg=4)),
            ('line-half-tie', 7, dict(nx=4, ny=2)),
            ('line-point', 7, dict(nx=0, ny=0)),
            ('line-vertical', 7, dict(nx=4, ny=2, arg=1)),
            ('line-right-edge', 7, dict(dx=width-2, nx=4, ny=2)),
            ('line-up-underflow', 7, dict(dy=0, nx=4, ny=2, arg=8)),
            ('line-vertical-up', 7, dict(dy=0, nx=4, ny=2, arg=9)),
            ('line-down-y1023', 7, dict(dy=1023, nx=4, ny=2, arg=1)),
            ('lmmv', 8, {}), ('lmmm-overlap', 9, dict(sx=13, sy=8, dx=14)),
            ('lmcm', 10, {}), ('lmmc', 11, {}), ('hmmv', 12, {}),
            ('hmmm-overlap', 13, dict(sx=13, sy=8, dx=14)),
            ('ymmm', 14, dict(dx=width-4)), ('hmmc', 15, {}),
            ('hmmv-y-underflow', 12, dict(dy=0, arg=8)),
            ('lmmv-y-underflow', 8, dict(dy=0, arg=8)),
            ('lmmm-source-right-edge', 9, dict(sx=width-1, dx=width-2)),
            ('hmmm-source-right-edge', 13, dict(sx=width-1, dx=width-2)),
            ('hmmv-nx-zero', 12, dict(nx=0, ny=1)),
            ('hmmc-nx-one', 15, dict(nx=1, ny=1)),
            ('lmmc-stop-after-two', 11, dict(stop=2)),
            ('lmcm-stop-after-two', 10, dict(stop=2)),
            ('hmmv-early-stop', 12, dict(nx=128, ny=32, early_stop=True)),
            ('lmmv-display-on', 8, dict(display=True, nx=128, ny=8)),
        ]
        if suite == 'vertical':
            tests = [(f'{cmd}-y-{direction}', cmd,
                      dict(sy=y, dy=y, nx=7, ny=3, arg=arg))
                     for cmd in (8, 9, 10, 11, 12, 13, 14, 15)
                     for direction, y, arg in (('up', 0, 8), ('down', 1023, 0))]
            tests += [(f'{cmd}-{side}-up', cmd, dict(sy=sy, dy=dy, nx=7, ny=3, arg=8))
                      for cmd in (9, 13, 14)
                      for side, sy, dy in (('source', 0, 8), ('destination', 8, 0))]
        elif suite == 'line':
            tests = [(f'line-{major}-{minor}-{axis}', 7, dict(nx=major,ny=minor,arg=axis))
                     for major,minor in ((0,0),(1,1),(2,1),(3,1),(3,2),(4,1),
                                         (4,2),(5,2),(5,3),(6,3),(7,3),(9,4))
                     for axis in (0,1)]
            tests += [(f'line-clip-tie-{axis}',7,dict(dx=width-1,nx=2,ny=1,arg=axis)) for axis in (0,1)]
        elif suite in ('x-edge','x-left'):
            tests = [(f'{cmd}-x-{x}', cmd, dict(sx=x,dx=x,nx=7,ny=2,arg=4 if suite=='x-left' else 0))
                     for cmd in range(4,16) for x in (width,511)]
        elif suite in ('reuse-y','reuse-down'):
            tests = [(f'{cmd}-{direction}-{part}',cmd,
                      dict(sy=y,dy=y,nx=7,ny=3,arg=arg,keep_y=part=='reuse'))
                     for cmd in (12,15,10)
                     for direction,y,arg in ((('down',1023,0),) if suite=='reuse-down' else (('down',1023,0),('up',0,8)))
                     for part in ('first','reuse')]
        for name, cmd, options in tests:
            c = dict(name=name, mode=mode, width=width, bits=bits, cmd=cmd,
                     sx=13, sy=3, dx=17, dy=8, nx=7, ny=2,
                     color=165 if cmd != 6 else (1 << bits)-1, arg=0, op=0)
            c.update(options)
            if cmd == 7:
                c['seed'] = 'zero'
            if suite in ('x-edge','x-left') and cmd == 6:
                c['seed'] = 'zero'
            result.append(c)
    assert len(result) < 256
    return result


def generate(out, suite='main'):
    out.mkdir(parents=True, exist_ok=False)
    root = out.resolve().as_posix()
    table = cases(suite)
    (out/'cases.json').write_text(json.dumps(table, indent=2)+'\n')
    seed = random.Random(1515).randbytes(131072)
    rom = bytearray(b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0'))
    # C-BIOS calls INIT with page 1 selected. Mirror its primary slot into page 2
    # before execution crosses 8000h in this 32 KiB cartridge.
    rom += bytes.fromhex('dba847e60c07074f78e6cfb1d3a8')
    # VR=1 selects the 64K DRAM configuration used by the 128 KiB machine.
    rom += register(8, 10)+register(9, 128)+register(18, 0)
    for ident, c in enumerate(table):
        vram = bytearray(seed)
        if 'seed' in c:
            vram[:] = bytes(len(vram))
            if c['seed'] in ('found', 'unequal'):
                x, y = c['sx']+2, c['sy']
                ppb = 8//c['bits']
                address = (y*(c['width']//ppb)+x//ppb) & 131071
                color = c['color'] if c['seed'] == 'found' else 1
                vram[address] = color << ((ppb-1-x % ppb)*c['bits'])
        (out/f'seed-{ident}.bin').write_bytes(vram)
        rom += register(46, 0)+register(0, c['mode']//2)+register(1, 64 if c.get('display') else 0)
        # The reference updates its debug address view at a later line boundary.
        rom += bytes.fromhex('06ff10fe')
        rom += output(0x2E, ident)
        regs = struct.pack('<6H3B', *(c[k] for k in ('sx','sy','dx','dy','nx','ny','color','arg')), 0)
        for reg, value in enumerate(regs[:14], 32):
            if c.get('keep_y') and reg in (34,35,38,39):
                continue
            rom += register(reg, value)
        rom += register(17, 172)+register(46, c['cmd']*16+c['op'])+register(15, 2)
        rom += bytes.fromhex('db993200c1')  # First S#2 sample: diagnostic timing, not a stable value.
        if c.get('early_stop'):
            rom += register(46, 0)
        if c['cmd'] in (10, 11, 15):
            rom += bytes.fromhex('1100002110c1')  # DE=count; HL=readback buffer.
            loop = len(rom)
            rom += bytes.fromhex('db9947')  # B=S#2.
            if c['cmd'] == 10:
                rom += bytes.fromhex('e680c2')
                ready_patch = len(rom); rom += bytes(2)
                rom += bytes.fromhex('78e601ca')
                end_patch = len(rom); rom += bytes(2)
                rom += bytes([0xC3])+struct.pack('<H', 0x4000+loop)
                struct.pack_into('<H', rom, ready_patch, 0x4000+len(rom))
                rom += register(15, 7)+bytes.fromhex('db997723')+register(15, 2)
            else:
                rom += bytes.fromhex('e601ca')
                end_patch = len(rom); rom += bytes(2)
                rom += bytes.fromhex('78e680ca')+struct.pack('<H',0x4000+loop)
                rom += bytes.fromhex('7bd39b')
            rom += bytes.fromhex('13')
            # Limit malformed transfer loops to 1024 samples, preserving a diagnostic flag.
            rom += bytes.fromhex('7afe04ca')
            abort_patch = len(rom); rom += bytes(2)
            if c.get('stop'):
                rom += bytes.fromhex('7bfe02c2')+struct.pack('<H',0x4000+loop)
                rom += register(46, 0)
            else:
                rom += bytes([0xC3])+struct.pack('<H',0x4000+loop)
            finish_jump = len(rom)
            rom += bytes([0xC3, 0, 0])
            struct.pack_into('<H', rom, abort_patch, 0x4000+len(rom))
            rom += bytes.fromhex('3e013204c1')+register(46, 0)
            struct.pack_into('<H', rom, end_patch, 0x4000+len(rom))
            struct.pack_into('<H', rom, finish_jump+1, 0x4000+len(rom))
            rom += bytes.fromhex('ed5302c1')
        else:
            # Count actual CPU status polls; this includes fixed setup/readback
            # overhead and is not a direct measurement of VDP bus cycles.
            rom += bytes.fromhex('110000db9913e60120f9ed5308c1')
        rom += register(15, 2)+bytes.fromhex('db993201c1')
        for status, address in ((7, 0xC105), (8, 0xC106), (9, 0xC107)):
            rom += register(15, status)+bytes([0xDB,0x99,0x32,address & 255,address >> 8])
        rom += output(0x2F, ident)
    rom += output(0x2D, 165)+bytes.fromhex('76')
    assert len(rom) <= 32768, len(rom)
    (out/'probe.rom').write_bytes(rom+bytes(32768-len(rom)))
    names = ': SEED-PATH CASE\n'+''.join(f'{i} OF S" {root}/seed-{i}.bin" ENDOF\n' for i in range(len(table)))+'ENDCASE ;\n'
    names += ': CAPTURE-PATH CASE\n'+''.join(f'{i} OF S" {root}/native-{i}.bin" ENDOF\n' for i in range(len(table)))+'ENDCASE ;\n'
    forth = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/probe.rom" LOAD-CART MSX-RESET
VARIABLE PROBE-DONE VARIABLE PROBE-COUNT
{names}
: SEED {{ id | file -- }}
 id SEED-PATH R/O BIN OPEN-FILE THROW TO file
 VRAM 131072 file READ-FILE THROW 131072 <> IF -1 THROW THEN file CLOSE-FILE THROW
 64 0 DO 0 $C100 I + WRITE LOOP ;
: CAPTURE {{ id | file -- }}
 id CAPTURE-PATH W/O BIN CREATE-FILE THROW TO file
 VRAM 131072 file WRITE-FILE THROW VREG 32 + 15 file WRITE-FILE THROW
 64 0 DO $C100 I + READ PAD I + C! LOOP PAD 64 file WRITE-FILE THROW
 file CLOSE-FILE THROW 1 PROBE-COUNT +! ;
: PROBE-OUT {{ value port -- }}
 value port PORT-WRITE
 port 255 AND CASE 46 OF value SEED ENDOF 47 OF value CAPTURE ENDOF
 45 OF value 165 = PROBE-DONE ! ENDOF ENDCASE ;
' PROBE-OUT PORT-OUT-XT !
: PROBE-RUN 1200 0 DO RUN-FRAME PROBE-DONE @ IF LEAVE THEN LOOP
 PROBE-DONE @ 0= IF -1 THROW THEN ; PROBE-RUN
." Cases: " PROBE-COUNT @ . CR .S BYE
'''
    (out/'sigma.fs').write_text(forth, encoding='utf-8')
    tcl = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
set probe_root {ROOT}
proc seed {} {
 set id $::wp_last_value
 set f [open [file join $::probe_root seed-$id.bin] rb];fconfigure $f -translation binary
 debug write_block VRAM 0 [read $f];close $f
 debug write_block memory 49408 [string repeat "\\x00" 64]
}
proc capture {} {
 set id $::wp_last_value
 set f [open [file join $::probe_root reference-$id.bin] wb];fconfigure $f -translation binary
 puts -nonewline $f [debug read_block VRAM 0 131072]
 puts -nonewline $f [debug read_block {VDP regs} 32 15]
 puts -nonewline $f [debug read_block memory 49408 64];close $f
}
proc done {} {set f [open [file join $::probe_root reference-done.txt] w];puts $f $::wp_last_value;close $f;exit}
debug watchpoint create -type write_io -address 46 -command seed
debug watchpoint create -type write_io -address 47 -command capture
debug watchpoint create -type write_io -address 45 -command done
after time 200 {exit}
set power on
'''.replace('ROOT', root)
    (out/'reference.tcl').write_text(tcl, encoding='utf-8')


def compare(out):
    result = []
    assert (out/'reference-done.txt').read_text().strip() == '165'
    for i, c in enumerate(json.loads((out/'cases.json').read_text())):
        a, b = (out/f'native-{i}.bin').read_bytes(), (out/f'reference-{i}.bin').read_bytes()
        assert len(a) == len(b) == 131151
        ram_a, ram_b = a[131087:], b[131087:]
        result.append({'id':i, 'case':c, 'vram_differences':sum(x!=y for x,y in zip(a[:131072],b[:131072])),
                       'native_registers':list(a[131072:131087]), 'reference_registers':list(b[131072:131087]),
                       'native_cpu':list(ram_a[:8]), 'reference_cpu':list(ram_b[:8]),
                       'native_ce_polls':int.from_bytes(ram_a[8:10],'little'),
                       'reference_ce_polls':int.from_bytes(ram_b[8:10],'little'),
                       'transfer_samples_different':sum(x!=y for x,y in zip(ram_a[16:],ram_b[16:]))})
    (out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'cases':len(result), 'vram_different_cases':sum(bool(c['vram_differences']) for c in result),
                      'register_different_cases':sum(c['native_registers']!=c['reference_registers'] for c in result)},indent=2))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--compare',action='store_true')
    p.add_argument('--suite',choices=('main','vertical','line','x-edge','x-left','reuse-y','reuse-down'),default='main')
    a=p.parse_args()
    compare(a.output) if a.compare else generate(a.output,a.suite)
