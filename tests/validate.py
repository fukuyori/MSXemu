"""Independent device references, cartridge/CLI and snapshot integration tests."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import time
import zipfile
import zlib
from generate_fixtures import generate
from vdp_commands import command_tests, state_tests as command_state_tests
from v9958 import video_tests as v9958_video_tests, port_tests as v9958_port_tests, state_tests as v9958_state_tests
from large_roms import large_rom_tests
from regions import region_tests
from pal import pal_tests
from palette import palette_tests
from vram_banks import bank_tests
from command_cpu import cpu_tests as command_cpu_tests
from command_boundaries import boundary_states as command_boundary_states
from display_phase import display_tests
from sprite_mode2 import sprite_tests
from v9958_reference import reference_tests as v9958_reference_tests
from peripherals import peripheral_tests
from opll import opll_tests
from music import music_tests
from music_state import music_state_tests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build' / 'validation'
OUT.mkdir(parents=True, exist_ok=True)
parser = argparse.ArgumentParser()
parser.add_argument('--sigma', default=os.environ.get('SIGMA', r'C:\Program Files\FORTH Sigma\sigma.exe'))
args = parser.parse_args()
results = []
log = []

def run(arguments, marker=None, timeout=60):
    p = subprocess.run([args.sigma, *arguments], cwd=ROOT, text=True, encoding='utf-8', errors='replace', capture_output=True, timeout=timeout)
    output = p.stdout + p.stderr
    log.append({'args': arguments, 'code': p.returncode, 'output': output})
    if p.returncode or (marker and marker not in output):
        raise AssertionError(output)
    return output

def forth(name, body):
    path = OUT / (name + '.fs')
    path.write_text('INCLUDE src/msx.fs\nALSO EXTENSION ALSO Z80 ALSO MSX\n' + body + '\n." PASS" CR .S BYE\n', encoding='utf8')
    return run([str(path.relative_to(ROOT))], 'PASS')

def check(name, fn):
    start = time.perf_counter()
    fn()
    results.append({'name': name, 'passed': True, 'seconds': round(time.perf_counter()-start, 3)})
    print('PASS', name, flush=True)

def write_file(address, count, name):
    return f'S" build/validation/{name}" W/O BIN CREATE-FILE THROW >R {address} {count} R@ WRITE-FILE THROW R> CLOSE-FILE THROW'

def mapper_tests():
    body = ': ASSERT 0= IF -1 THROW THEN ;\n'
    for mapper in range(4):
        sizes = [8192, 16384, 32768] if mapper == 0 else [65536, 131072, 262144, 524288, 1048576, 2097152] + ([4194304] if mapper == 2 else [])
        for size in sizes:
            body += f'{mapper} MAPPER ! S" build/fixtures/banks-{size}.rom" LOAD-CART MSX-RESET 20 SLOT-A ! REMAP\n'
            for window in range(4):
                expected = (window if mapper in [0,3] else window%2 if mapper==2 else 0) % (size//8192)
                body += f'{16384+window*8192} READ {expected} = ASSERT\n'
            if mapper:
                for bank in [0, 1, 7, 31, 63, 64, 127, 128, 255]:
                    for window in range(4):
                        if mapper == 1:
                            register = 24576+window*2048
                            expected = bank % (size//8192)
                        elif mapper == 2:
                            register = 24576+(window//2)*4096
                            expected = (2*bank+window%2) % (size//8192)
                        else:
                            if window == 0:
                                continue
                            register = 16384+window*8192
                            expected = bank % (size//8192)
                        body += f'{bank} {register} WRITE {16384+window*8192} READ {expected & 255} = ASSERT\n'
                        body += f'{16385+window*8192} READ {expected >> 8} = ASSERT\n'
    body += 'DEPTH 0= ASSERT'
    forth('mappers', body)

def additional_bus_tests():
    body = ''': ASSERT 0= IF -1 THROW THEN ;
32768 BIOS# ! BIOS 32768 85 FILL
0 MAPPER ! S" build/fixtures/banks-16384.rom" LOAD-CART MSX-RESET
: ALL-SUBSLOTS
4 0 DO I { slot -- }
 MSX-RESET 1 EXPANDED slot + C!
 1 DEVICES slot 4 * + C! 2 DEVICES slot 4 * + 1+ C!
 0 DEVICES slot 4 * + 2 + C! 3 DEVICES slot 4 * + 3 + C!
 slot 85 * SLOT-A !
 256 0 DO I SUBSLOTS slot + C! REMAP
  4 0 DO I 16384 * { address -- }
   102 RAM address + C!
   address DEVICE { dev -- }
   address READ
   dev 3 = IF 102 ELSE dev 1 = address 32768 < AND IF 85
    ELSE dev 2 = address 16384 49152 WITHIN AND IF address 8192 / 2 MOD ELSE 255 THEN THEN THEN
   = ASSERT
   119 address WRITE RAM address + C@ dev 3 = IF 119 ELSE 102 THEN = ASSERT
  LOOP
 LOOP
LOOP ; ALL-SUBSLOTS
PSG-RESET 0 0 PSG-STORE 0 1 PSG-STORE 0 ZX-TONE-PERIOD 1 = ASSERT
15 13 PSG-STORE 1000 PSG-TO 15 13 PSG-STORE ZX-ENV-STEP @ 31 = ASSERT ZX-ENV-COUNT @ 0= ASSERT
'''
    forth('subslots-and-envelope',body)

def reference_picture(vram, regs):
    # Deliberately use character cells and local coordinates, not the emulator's beam loop.
    def get(a): return vram[a & 16383]
    backdrop = regs[7] & 15
    mode = 0 if regs[1]&16 else 2 if regs[0]&2 else 3 if regs[1]&8 else 1
    picture = bytearray([backdrop]*49152)
    for y in range(192):
        for x in range(256):
            if mode == 0:
                if not 8 <= x < 248: continue
                tile = get((regs[2]&15)*1024+(y//8)*40+(x-8)//6)
                bits = get((regs[4]&7)*2048+tile*8+y%8)
                value = regs[7]>>4 if bits & (128>>((x-8)%6)) else backdrop
            else:
                tile = get((regs[2]&15)*1024+(y//8)*32+x//8)
                if mode == 3:
                    pair = get((regs[4]&7)*2048+tile*8+(y%32)//4)
                    value = pair&15 if x%8>=4 else pair>>4
                else:
                    if mode == 2:
                        offset = (y//64)*2048+tile*8+y%8
                        bits = get(((regs[4]&4)*2048) | (offset & (((regs[4]&3)*2048)|2047)))
                        pair = get(((regs[3]&128)*64) | (offset & (((regs[3]&127)*64)|63)))
                    else:
                        bits = get((regs[4]&7)*2048+tile*8+y%8)
                        pair = get(regs[3]*64+tile//8)
                    value = pair>>4 if bits & (128>>(x%8)) else pair&15
                value = value or backdrop
            picture[y*256+x] = value
    return picture

def video_tests():
    rnd = random.Random(1983)
    for mode in range(4):
        vram = bytearray(rnd.randbytes(16384))
        regs = [2 if mode == 2 else 0, 0x50 if mode == 0 else 0x48 if mode == 3 else 0x40, 6, 255 if mode == 2 else 128, 3 if mode == 2 else 0, 54, 7, 0xf4]
        vram[6912] = 208
        (OUT/'vram.bin').write_bytes(vram)
        body = 'S" build/validation/vram.bin" R/O BIN OPEN-FILE THROW >R VRAM 16384 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW\n'
        body += '\n'.join(f'{v} VREG {i} + C!' for i,v in enumerate(regs))
        body += '\n0 SPRITE-LINE 59736 V-TO\n'+write_file('PICTURE',49152,f'mode-{mode}.bin')
        forth('video',body)
        actual = (OUT/f'mode-{mode}.bin').read_bytes()
        expected = reference_picture(vram,regs)
        assert actual == expected, (mode, next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b), None))
    # Five overlapping sprites: priority, 4-per-line limit, early clock, magnification and 16x16.
    body = ''': ASSERT 0= IF -1 THROW THEN ;
64 1 V-REG! 54 5 V-REG! 7 6 V-REG! 3 7 V-REG!
VRAM 14336 + 2048 255 FILL
: ATTRS 5 0 DO 9 VRAM 6912 + I 4 * + C! 40 VRAM 6913 + I 4 * + C!
0 VRAM 6914 + I 4 * + C! I 1+ VRAM 6915 + I 4 * + C! LOOP 208 VRAM 6932 + C! ;
ATTRS 10 SPRITE-LINE VSTATUS @ 95 AND 68 = ASSERT
SPR-COLOR 40 + C@ 1 = ASSERT
10 VLINE ! 0 VDRAW ! 48 DRAW-TO-X VSTATUS @ 32 AND 0<> ASSERT
67 1 V-REG! 128 VRAM 6915 + C! 10 SPRITE-LINE
SPR-COLOR 8 + C@ 0= ASSERT
129 VRAM 6915 + C! 10 SPRITE-LINE SPR-COLOR 8 + C@ 1 = ASSERT
'''
    forth('sprites',body)

LEVELS = [0,260,367,519,733,1036,1463,2067,2920,4125,5826,8230,11626,16422,23197,32767]
def ay_reference(shape, frames=1024):
    # A separate clock-by-clock AY model: tones /8, noise /16, envelope /16 PSG clocks.
    tone = [0,0,0]; tc = [0,0,0]; periods = [7,13,29]
    noise=1; nc=0; ec=0; step=15; attack=15 if shape&4 else 0; holding=False
    hold=bool(shape&1) if shape&8 else True
    alternate=bool(shape&2) if shape&8 else bool(attack)
    clock=0; next_tick=16; dc=None; data=bytearray()
    for sample in range(frames):
        target=sample*3579545//48000
        while next_tick<=target:
            clock+=1
            for c in range(3):
                tc[c]+=1
                if tc[c]>=periods[c]:tc[c]=0;tone[c]^=1
            if clock%2==0:
                nc+=1
                if nc>=3:nc=0;noise=(noise>>1)|(((noise^(noise>>3))&1)<<16)
                if not holding:
                    ec+=1
                    if ec>=2:
                        ec=0
                        if step:step-=1
                        else:
                            if alternate:attack^=15
                            if hold:holding=True
                            else:step=15
            next_tick+=16
        amplitudes=[LEVELS[step^attack],LEVELS[9],LEVELS[12]]
        value=sum(amplitudes[c] for c in range(3) if tone[c] and noise&1)//6
        scaled=value*65536
        if dc is None:dc=scaled
        delta=scaled-dc;dc+=(delta*317)>>16
        data+=struct.pack('<h',delta>>16)
    return data

def audio_tests():
    for shape in range(16):
        body = f'''PSG-RESET
7 0 PSG-STORE 13 2 PSG-STORE 29 4 PSG-STORE 3 6 PSG-STORE
0 7 PSG-STORE 16 8 PSG-STORE 9 9 PSG-STORE 12 10 PSG-STORE
2 11 PSG-STORE {shape} 13 PSG-STORE
{1023*3579545//48000} PSG-TO
'''+write_file('PCM','PCM# @ 2*',f'ay-{shape}.bin')
        forth('audio',body)
        actual=(OUT/f'ay-{shape}.bin').read_bytes()
        assert actual==ay_reference(shape), ('AY shape',shape)

def cli_states():
    base=['play.fs','--cart','build/fixtures/demo.rom','--headless']
    run(base+['--frames','180','--save-on-exit','build/validation/base.mss'],'Frames: 180')
    run(base+['--frames','20','--load-state','build/validation/base.mss','--save-on-exit','build/validation/restart.mss'],'Frames: 20')
    run(base+['--frames','200','--save-on-exit','build/validation/direct.mss'],'Frames: 200')
    assert (OUT/'restart.mss').read_bytes()==(OUT/'direct.mss').read_bytes()
    body='''LOAD-CBIOS S" build/fixtures/demo.rom" LOAD-CART MSX-RESET
: FRAMES 0 DO RUN-FRAME LOOP ;
180 FRAMES S" build/validation/same-base.mss" MSX-SAVE
20 FRAMES S" build/validation/same-direct.mss" MSX-SAVE
S" build/validation/same-base.mss" MSX-LOAD
20 FRAMES S" build/validation/same-restored.mss" MSX-SAVE
'''
    forth('same-process',body)
    assert (OUT/'same-restored.mss').read_bytes()==(OUT/'same-direct.mss').read_bytes()
    saved=(OUT/'base.mss').read_bytes()
    corruptions={'short':saved[:20],'trailing':saved+b'x','crc':saved[:-1]+bytes([saved[-1]^1]),'version':b'OTHER001'+saved[8:]}
    invalid=bytearray(saved);struct.pack_into('<q',invalid,64+8*8,70000)
    struct.pack_into('<I',invalid,32,zlib.crc32(invalid[64:]));struct.pack_into('<I',invalid,36,zlib.crc32(invalid[:36]));corruptions['register']=invalid
    invalid=bytearray(saved)
    var_count=struct.unpack_from('<I',saved,24)[0]
    bank_offset=64+var_count*8+65536+16384+49152+8+256+256+16+2+4+4+16
    struct.pack_into('<q',invalid,bank_offset,-1)
    struct.pack_into('<I',invalid,32,zlib.crc32(invalid[64:]));struct.pack_into('<I',invalid,36,zlib.crc32(invalid[:36]));corruptions['bank']=invalid
    invalid=bytearray(saved);invalid[64+var_count*8+65536+16384]=255
    struct.pack_into('<I',invalid,32,zlib.crc32(invalid[64:]));struct.pack_into('<I',invalid,36,zlib.crc32(invalid[:36]));corruptions['pixel']=invalid
    for name,data in corruptions.items():(OUT/f'bad-{name}.mss').write_bytes(data)
    body='''LOAD-CBIOS S" build/fixtures/demo.rom" LOAD-CART MSX-RESET
RUN-FRAME S" build/validation/unchanged-before.mss" MSX-SAVE
: ASSERT 0= IF -1 THROW THEN ;
'''
    for name in corruptions:
        body+=f'S" build/validation/bad-{name}.mss" \' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP\n'
    body+='S" build/validation" \' MSX-SAVE CATCH DUP 0<> ASSERT DROP 2DROP\n'
    body+='S" build/validation/unchanged-after.mss" MSX-SAVE'
    forth('reject',body)
    assert (OUT/'unchanged-before.mss').read_bytes()==(OUT/'unchanged-after.mss').read_bytes()
    # Identity rejection for another cartridge and BIOS, and protection of input files.
    body='''LOAD-CBIOS S" build/fixtures/banks-32768.rom" LOAD-CART MSX-RESET
: ASSERT 0= IF -1 THROW THEN ;
S" build/validation/base.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/fixtures/banks-32768.rom" ' MSX-SAVE CATCH DUP -4702 = ASSERT DROP 2DROP
'''
    forth('identity',body)
    body='''LOAD-CBIOS S" build/fixtures/demo.rom" LOAD-CART MSX-RESET
: ASSERT 0= IF -1 THROW THEN ;
BIOS DUP C@ 1 XOR SWAP C!
S" build/validation/base.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
'''
    forth('bios-identity',body)
    with zipfile.ZipFile(OUT/'demo.zip','w') as z:z.writestr('folder/DEMO.ROM',(ROOT/'build/fixtures/demo.rom').read_bytes())
    run(['play.fs','--cart','build/validation/demo.zip','--headless','--frames','1'],'Frames: 1')
    # All synthetic mapper configurations also resume exactly in a fresh process.
    for mapper in ['normal','ascii8','ascii16','konami']:
        size=32768 if mapper=='normal' else 131072
        b=['play.fs','--cart',f'build/fixtures/banks-{size}.rom','--mapper',mapper,'--headless']
        run(b+['--frames','2','--save-on-exit','build/validation/map-base.mss'],'Frames: 2')
        run(b+['--frames','2','--load-state','build/validation/map-base.mss','--save-on-exit','build/validation/map-resume.mss'],'Frames: 2')
        run(b+['--frames','4','--save-on-exit','build/validation/map-direct.mss'],'Frames: 4')
        assert (OUT/'map-resume.mss').read_bytes()==(OUT/'map-direct.mss').read_bytes(),mapper

def rejected_cli():
    def reject(options):
        r=subprocess.run([args.sigma,'play.fs',*options],cwd=ROOT,capture_output=True,text=True,encoding='utf8',errors='replace')
        text=r.stdout+r.stderr
        log.append({'args':['play.fs',*options],'code':r.returncode,'output':text})
        assert r.returncode!=0 and 'Frames:' not in text, text
    for options in [['--frames'],['--frames','0'],['--frames','junk'],['--mapper','scc'],['--bios'],['--headless'],['--basic'],['--load-state'],['--unknown']]:reject(options)
    for count in [0,2]:
        name=OUT/f'ambiguous-{count}.zip'
        with zipfile.ZipFile(name,'w') as z:
            for i in range(count):z.writestr(f'{i}.rom',bytes(8192))
        reject(['--cart',str(name),'--headless','--frames','1'])
    (OUT/'oversized.rom').write_bytes(bytes(4194305))
    reject(['--cart',str(OUT/'oversized.rom'),'--headless','--frames','1'])

def auto_mapper_tests():
    def fixture(name, targets, size=65536, opcode=b'\x32'):
        data=bytearray(b'\xff'*size)
        data[:16]=b'AB\x10\x40'+bytes(12)
        instructions=b''.join(opcode+target.to_bytes(2,'little') for target in targets)
        data[8190:8190+len(instructions)]=instructions  # includes a bank/page boundary
        path=OUT/(name+'.rom');path.write_bytes(data)
        return path.relative_to(ROOT).as_posix()
    paths={
        'ascii8':fixture('auto8',[0x6800,0x7800]*4),
        'ascii16':fixture('auto16',[0x6000,0x7000]*4),
        'konami':fixture('auto-konami',[0x8000,0xa000]*4,opcode=b'\xed\x43'),
    }
    for mapper,path in paths.items():
        run(['play.fs','--cart',path,'--headless','--frames','1'],f'Mapper auto: {mapper}')
        run(['play.fs','--mapper','auto','--cart',path,'--headless','--frames','1'],f'Mapper auto: {mapper}')
        with zipfile.ZipFile(OUT/'auto.zip','w') as z:z.writestr('folder/GAME.MX1',(ROOT/path).read_bytes())
        run(['play.fs','--cart','build/validation/auto.zip','--headless','--frames','1'],f'Mapper auto: {mapper}')
    for size in [8192,16384,32768]:
        path=fixture(f'auto-normal-{size}',[],size)
        run(['play.fs','--cart',path,'--headless','--frames','1'],'Mapper auto: normal')
    uncertain=[fixture('auto-none',[]),fixture('auto-one-selector',[0x6000]*10),
               fixture('auto-tie',[0x6800,0x7800,0x8000,0xa000]*4)]
    scc=fixture('auto-scc',[0x5000,0x9000,0xb000]*4)
    for path in uncertain+[scc]:
        p=subprocess.run([args.sigma,'play.fs','--cart',path,'--headless','--frames','1'],cwd=ROOT,capture_output=True,text=True,encoding='utf8',errors='replace')
        output=p.stdout+p.stderr;log.append({'args':[path],'code':p.returncode,'output':output})
        assert p.returncode and 'Mapper evidence:' in output and 'Frames:' not in output,output
        assert ('Konami SCC' in output) if path==scc else ('Specify --mapper' in output),output
        for order in [ ['--mapper','ascii16','--cart',path], ['--cart',path,'--mapper','ascii8'] ]:
            output=run(['play.fs',*order,'--headless','--frames','1'],'Frames: 1')
            assert 'Mapper auto:' not in output
    # A rejected guess must not replace the previously loaded cartridge or resolved mapper.
    forth('auto-transaction',f'''0 MAPPER ! S" build/fixtures/demo.rom" LOAD-CART
VARIABLE OLD-CART CART @ OLD-CART !
: ASSERT 0= IF -1 THROW THEN ;
TRUE MAPPER-AUTO !
S" {uncertain[0]}" ' LOAD-CART CATCH DUP -4703 = ASSERT DROP 2DROP
CART @ OLD-CART @ = ASSERT MAPPER @ 0= ASSERT CART# @ 32768 = ASSERT
''')

def msx2_forth(name, machine, body):
    return forth(name, f'{machine} MACHINE ! LOAD-CBIOS MSX-RESET\nVARIABLE CHECK#\n: ASSERT 1 CHECK# +! 0= IF ." FAIL check " CHECK# @ . CR -1 THROW THEN ;\n' + body)

def msx2_port_tests():
    # Port protocols from the V9938 data book: R#14 high address, carry rules, palette,
    # indirect registers, status S#1/S#2, mapper ports, RTC nibbles and MSX2+ F4h.
    body = r''': VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
: WADDR ( address -- ) DUP 14 RSHIFT 14 VW! DUP 255 AND V2-CONTROL! 8 RSHIFT 63 AND 64 OR V2-CONTROL! ;
: RADDR ( address -- ) DUP 14 RSHIFT 14 VW! DUP 255 AND V2-CONTROL! 8 RSHIFT 63 AND V2-CONTROL! ;
: T1-ADDR
 $15234 WADDR 171 V2-DATA! VRAM $15234 + C@ 171 = ASSERT
 6 0 VW! 96 1 VW! $7FFF WADDR 1 V2-DATA! 2 V2-DATA! VRAM $8000 + C@ 2 = ASSERT 14 VR@ 2 = ASSERT
 0 0 VW! 64 1 VW! $7FFF WADDR 1 V2-DATA! 3 V2-DATA! VRAM $4000 + C@ 3 = ASSERT 14 VR@ 1 = ASSERT
 $15234 RADDR V2-DATA@ 171 = ASSERT ;
T1-ADDR
: T2-PALETTE
 3 16 VW! $52 V2-PALETTE! 6 V2-PALETTE! PALREG 6 + C@ $52 = ASSERT PALREG 7 + C@ 6 = ASSERT
 V2-RGB 3 CELLS + @ 5 LEVEL 16 LSHIFT 6 LEVEL 8 LSHIFT OR 2 LEVEL OR = ASSERT 16 VR@ 4 = ASSERT
 15 16 VW! 0 V2-PALETTE! 0 V2-PALETTE! 16 VR@ 0= ASSERT ;
T2-PALETTE
: T3-INDIRECT
 32 17 VW! 1 V2-INDIRECT! 2 V2-INDIRECT! 32 VR@ 1 = ASSERT 33 VR@ 2 = ASSERT 17 VR@ 34 = ASSERT
 172 17 VW! 9 V2-INDIRECT! 9 V2-INDIRECT! 17 VR@ 172 = ASSERT 44 VR@ 9 = ASSERT ;
T3-INDIRECT
: T4-STATUS
 1 15 VW! V2-STATUS@ 254 AND 0= ASSERT
 2 15 VW! V2-STATUS@ 12 AND 12 = ASSERT 0 15 VW!
 MSX-RESET 16 0 VW! 50 19 VW! 0 23 VW!
 50 LINE-TICKS * DUP CYCLES ! DEVICES-TO V2-FH @ 0= ASSERT
 50 LINE-TICKS * 214 + DUP CYCLES ! DEVICES-TO V2-FH @ 1 = ASSERT INT-FROM @ NEVER <> ASSERT
 1 15 VW! V2-STATUS@ 1 AND 1 = ASSERT V2-FH @ 0= ASSERT
 INT-FROM @ CYCLES @ > ASSERT 0 15 VW!
 MSX-RESET 16 0 VW! 10 23 VW! 40 19 VW!
 30 LINE-TICKS * DUP CYCLES ! DEVICES-TO V2-FH @ 0= ASSERT
 30 LINE-TICKS * 214 + DUP CYCLES ! DEVICES-TO V2-FH @ 1 = ASSERT 0 23 VW! 0 0 VW! ;
T4-STATUS
\ GRAPHIC4 commands: HMMV fill, HMMM copy, HMMC stream, CE in S#2.
: CMDREGS ( dx dy nx ny -- ) 42 VW! 0 43 VW! 40 VW! 0 41 VW! 38 VW! 0 39 VW! 36 VW! 0 37 VW! ;
: T5-COMMANDS
 6 0 VW! 96 1 VW! 0 45 VW!
 10 5 20 3 CMDREGS 119 44 VW! 192 46 VW!
 3 0 DO 10 0 DO VRAM 5 J + 128 * 5 + I + + C@ 119 = ASSERT LOOP LOOP
 VRAM 5 128 * 4 + + C@ 0= ASSERT VRAM 5 128 * 15 + + C@ 0= ASSERT VRAM 8 128 * 5 + + C@ 0= ASSERT
 2 15 VW! V2-STATUS@ 1 AND 1 = ASSERT CMD-END @ CYCLES ! V2-STATUS@ 1 AND 0= ASSERT
 10 32 VW! 0 33 VW! 5 34 VW! 0 35 VW! 100 50 20 3 CMDREGS 208 46 VW!
 3 0 DO 10 0 DO VRAM 50 J + 128 * 50 + I + + C@ 119 = ASSERT LOOP LOOP
 0 0 4 2 CMDREGS 1 44 VW! 240 46 VW! CMD @ 15 = ASSERT
 2 44 VW! 3 44 VW! CMD @ 15 = ASSERT V2-STATUS@ 128 AND 128 = ASSERT 4 44 VW! CMD @ 0= ASSERT
 VRAM C@ 1 = ASSERT VRAM 1+ C@ 2 = ASSERT VRAM 128 + C@ 3 = ASSERT VRAM 129 + C@ 4 = ASSERT 0 15 VW! ;
T5-COMMANDS
: T6-MAPPER
 MAPREG C@ 3 = ASSERT 253 PORT-READ 2 224 OR = ASSERT
 5 253 PORT-WRITE 253 PORT-READ 5 224 OR = ASSERT
 12 SLOT-A ! 8 SUBSLOTS 3 + C! REMAP 90 16384 WRITE MAPRAM 5 16384 * + C@ 90 = ASSERT 16384 READ 90 = ASSERT
 15 SLOT-A ! 0 SUBSLOTS 3 + C! REMAP 0 READ SUBROM C@ = ASSERT 1 READ SUBROM 1+ C@ = ASSERT ;
T6-MAPPER
: T7-RTC
 13 180 PORT-WRITE 2 181 PORT-WRITE 0 180 PORT-WRITE 10 181 PORT-WRITE 181 PORT-READ 250 = ASSERT
 RTC 32 + C@ 10 = ASSERT 14 180 PORT-WRITE 181 PORT-READ 255 = ASSERT
 244 PORT-READ 255 = ASSERT ;
T7-RTC
'''
    msx2_forth('msx2-ports', 1, body)
    msx2_forth('msx2plus-ports', 2, r''': T1 1 V2-CONTROL! 143 V2-CONTROL! V2-STATUS@ 254 AND 4 = ASSERT
 244 PORT-READ 255 = ASSERT 128 244 PORT-WRITE 244 PORT-READ 127 = ASSERT
 DEVICES 13 + C@ 6 = ASSERT 0 MUSICROM 16384 CRC32 0<> ASSERT ; T1''')

G7_SPRITE = [0, 1, 12, 13, 96, 97, 108, 109, 157, 3, 28, 31, 224, 227, 252, 255]

def msx2_sprites2(get, regs, vy, mode, line, st):
    # Sprite mode 2 as described in the data book (SPRITE MODE 2, 2.1-2.8, Setting the
    # Sprite Colors): 8 per line, Y=216 ends the list, per-line colour/EC/CC/IC bytes at
    # attribute base - 512, CC ORs within its preceding non-CC group.
    # The collision Y counter precedes the displayed row by one (R17 CPU probe).
    if regs[8] & 2: return
    size = 16 if regs[1] & 2 else 8; mag = 2 if regs[1] & 1 else 1
    attr = ((regs[11] & 3) << 15) | ((regs[5] & 0xfc) << 7)
    pat = (regs[6] & 63) << 11; tp = regs[8] & 32
    buf = [None]*256; count = 0; shown = 0
    st['s0'] &= ~64
    for n in range(32):
        st['s0'] = (st['s0'] & 224) | n
        a = attr + 4*n
        if get(a) == 216: break
        r = (vy - get(a) - 1) & 255
        if r >= size*mag: continue
        if count == 8:
            st['s0'] = (st['s0'] & 224) | 64 | n
            st['overflow_seen'] = True
            break
        count += 1; r //= mag
        sx = get(a+1); p = get(a+2) & (252 if size == 16 else 255)
        cb = get(attr - 512 + 16*n + r); c = cb & 15; cc = cb & 64; ic = cb & 32
        if cb & 128: sx -= 32
        if cc and not shown: continue
        if not cc: shown = n+1
        if c == 0 and not tp: continue
        for i in range(size):
            if not get(pat + p*8 + r + (i//8)*16) & (128 >> (i % 8)): continue
            for m in range(mag):
                x = sx + i*mag + m
                if not 0 <= x < 256: continue
                e = buf[x]
                if cc:
                    if e is None: buf[x] = (c, False, shown)
                    elif e[2] == shown: buf[x] = (e[0] | c, e[1], shown)
                elif e:
                    if e[1] and not ic:
                        st['s0'] |= 32
                        if not st['hit'] and not regs[8] & 192:
                            st['hit'] = 1; st['x'] = x + 12; st['y'] = ((vy-regs[23]) & 255) + 7
                    if not ic: buf[x] = (e[0], True, e[2])
                else:
                    buf[x] = (c, not ic, shown)
    for x in range(256):
        if buf[x] is None: continue
        c = buf[x][0]
        if mode == 16: line[2*x], line[2*x+1] = c >> 2, c & 3
        elif mode == 28: line[2*x] = line[2*x+1] = G7_SPRITE[c]
        else: line[2*x] = line[2*x+1] = c

def msx2_reference(vram, regs, lines=192, blink=False, st=None, frame=0):
    # Independent per-dot model of the V9938 table layouts (Yamaha/ASCII data book).
    def get(a): return vram[a & 0x1ffff]
    back = regs[7] & 15; tp = regs[8] & 32
    def opaque(c): return c if c or tp else back
    mode = ((regs[1]>>4)&1) | ((regs[1]>>2)&2) | ((regs[0]<<1)&28)
    off = 0 if regs[9] & 128 else 10
    pic = bytearray(512*212)
    st = st if st is not None else {'s0': 0, 'hit': 0, 'x': 0, 'y': 0}
    # Special Functions 1: R#2 holds the odd page; the even page shows in the R#13 on-time
    # (blink) or, with R#9 EO, on even frames.
    even = (frame % 2 == 0) if regs[9] & 4 else blink
    page4 = ((regs[2]>>5)&3) & (2 if even else 3)
    page6 = ((regs[2]>>5)&1) & (0 if even else 1)
    for y in range(lines):
        vy = (y + regs[23]) & 255
        line = bytearray(512)
        for X in range(512):
            x = X // 2
            if not regs[1] & 64:
                c = regs[7] if mode == 28 else ((regs[7]>>2)&3 if X % 2 == 0 else regs[7]&3) if mode == 16 else back
            elif mode == 28:
                c = get(page6*65536 + vy*256 + x)
            elif mode == 20:
                b = get(page6*65536 + vy*256 + X//2)
                c = opaque(b >> 4 if X % 2 == 0 else b & 15)
            elif mode == 16:
                b = get(page4*32768 + vy*128 + X//4)
                c = (b >> (6 - 2*(X % 4))) & 3
                if c == 0 and not tp: c = (regs[7]>>2)&3 if X % 2 == 0 else regs[7]&3
            elif mode == 12:
                b = get(page4*32768 + vy*128 + x//2)
                c = opaque(b >> 4 if x % 2 == 0 else b & 15)
            elif mode == 9:
                if not 18 <= X < 498: c = back
                else:
                    n = (vy//8)*80 + (X-18)//6
                    f, b = opaque(regs[7] >> 4), back
                    if blink and get(((regs[10]&7)<<14) + ((regs[3]&0xf8)<<6) + n//8) & (128 >> (n % 8)):
                        f, b = opaque(regs[12] >> 4), opaque(regs[12] & 15)
                    bits = get(((regs[4]&63)<<11) + get(((regs[2]&0x7c)<<10) + n)*8 + vy % 8)
                    c = f if bits & (128 >> ((X-18) % 6)) else b
            elif mode == 1:
                if not 9 <= x < 249: c = back
                else:
                    t = get(((regs[2]&127)<<10) + (vy//8)*40 + (x-9)//6)
                    on = get(((regs[4]&63)<<11) + t*8 + vy % 8) & (128 >> ((x-9) % 6))
                    c = opaque(regs[7] >> 4) if on else back
            else:
                t = get(((regs[2]&127)<<10) + (vy//8)*32 + x//8)
                if mode == 2:
                    p = get(((regs[4]&63)<<11) + t*8 + (vy % 32)//4)
                    c = opaque(p >> 4 if x % 8 < 4 else p & 15)
                else:
                    if mode == 0:
                        bits = get(((regs[4]&63)<<11) + t*8 + vy % 8)
                        pair = get(((regs[10]&7)<<14) + regs[3]*64 + t//8)
                    else:
                        o = (vy//64)*2048 + t*8 + vy % 8
                        bits = get(((regs[4]&60)<<11) | (o & (((regs[4]&3)<<11)|2047)))
                        pair = get(((regs[10]&7)<<14) | ((regs[3]&128)<<6) | (o & (((regs[3]&127)<<6)|63)))
                    c = opaque(pair >> 4 if bits & (128 >> (x % 8)) else pair & 15)
            line[X] = c
        if regs[1] & 64 and mode in (8, 12, 16, 20, 28):
            msx2_sprites2(get, regs, vy, mode, line, st)
        pic[(y+off)*512:(y+off+1)*512] = line
    return pic

def msx2_video_tests():
    rnd = random.Random(1987)
    cases = {
        'g4': [6, 0x60, 0x3f, 0, 0, 0, 0, 0x05, 0x08, 0x00],
        'g4-page-scroll-tp': [6, 0x60, 0x7f, 0, 0, 0, 0, 0x03, 0x28, 0x80],
        'g1-high': [0, 0x40, 0x46, 0x9b, 0x21, 0, 0, 0xf4, 0x08, 0],
        'g2-high': [2, 0x40, 0x46, 0xff, 0x23, 0, 0, 0x04, 0x08, 0],
        'mc': [0, 0x48, 0x06, 0, 0x01, 0, 0, 0x07, 0x08, 0],
        't1': [0, 0x50, 0x0a, 0, 0x02, 0, 0, 0xf4, 0x08, 0],
        'off': [6, 0x20, 0x1f, 0, 0, 0, 0, 0x09, 0x08, 0],
        't2': [4, 0x50, 0x7f, 0xaf, 0x15, 0, 0, 0xf4, 0x08, 0],
        't2-blink': [4, 0x50, 0x4b, 0x6f, 0x2a, 0, 0, 0x37, 0x28, 0x80],
        'g5': [8, 0x40, 0x5f, 0, 0, 0, 0, 0x0d, 0x08, 0x80],
        'g5-tp-scroll': [8, 0x40, 0x3f, 0, 0, 0, 0, 0x06, 0x28, 0],
        'g5-off': [8, 0x00, 0x3f, 0, 0, 0, 0, 0x09, 0x08, 0x80],
        'g6': [0x0a, 0x40, 0x3f, 0, 0, 0, 0, 0x05, 0x08, 0x80],
        'g7': [0x0e, 0x40, 0x1f, 0, 0, 0, 0, 0xb7, 0x08, 0x80],
        'g7-page-tp-scroll': [0x0e, 0x40, 0x3f, 0, 0, 0, 0, 0x6b, 0x28, 0x80],
        'g7-off': [0x0e, 0x00, 0x1f, 0, 0, 0, 0, 0xd3, 0x08, 0x80],
        'g4-blink-page': [6, 0x60, 0x7f, 0, 0, 0, 0, 0x05, 0x08, 0x80],
        'g5-blink-page': [8, 0x40, 0x3f, 0, 0, 0, 0, 0x05, 0x08, 0x80],
        'g6-eo-even': [0x0a, 0x40, 0x3f, 0, 0, 0, 0, 0x05, 0x08, 0x84],
        'g7-eo-odd': [0x0e, 0x40, 0x3f, 0, 0, 0, 0, 0x05, 0x08, 0x84],
        'g7-blink-page': [0x0e, 0x40, 0x3f, 0, 0, 0, 0, 0x05, 0x08, 0x80],
        'g3-spr16': [4, 0x42, 0x06, 0xff, 0x03, 0, 0, 0x04, 0x08, 0],
        'g4-spr': [6, 0x40, 0x1f, 0, 0, 0, 0, 0x05, 0x08, 0x80],
        'g4-spr-tp-mag-scroll': [6, 0x43, 0x1f, 0, 0, 0, 0, 0x05, 0x28, 0x80],
        'g5-spr': [8, 0x42, 0x1f, 0, 0, 0, 0, 0x0b, 0x08, 0x80],
        'g6-spr-mag': [0x0a, 0x41, 0x1f, 0, 0, 0, 0, 0x05, 0x08, 0x80],
        'g7-spr16': [0x0e, 0x42, 0x1f, 0, 0, 0, 0, 0x6b, 0x08, 0x80],
    }
    for name, base in cases.items():
        vram = bytearray(rnd.randbytes(131072))
        regs = base + [0]*54
        regs[10] = 3 if 'high' in name else 2 if 't2' in name else 0
        regs[12] = 0x3a if 't2' in name else 0
        regs[23] = 37 if 'scroll' in name else 0
        regs[5] = 0xff; regs[11] = 3; regs[6] = 0x3f
        if 'spr' in name:
            # Attribute table 1FE00h: on-screen Y values so lines carry 0-9+ sprites;
            # the 216 terminator stops the list at sprite 27 in some cases.
            for n in range(32): vram[0x1fe00 + 4*n] = rnd.randrange(20, 27) if n % 2 else rnd.randrange(0, 212)
            for n in range(1, 32, 2):  # odd sprites: CC=0, IC=0, colour 1-15, so collisions occur
                for r in range(16): vram[0x1fc00 + 16*n + r] = rnd.randrange(1, 16)
            if 'mag' in name or '16' in name: vram[0x1fe00 + 4*27] = 216
        else:
            regs[8] |= 2  # sprites off (SPD)
        lines = 212 if regs[9] & 128 else 192
        (OUT/'vram2.bin').write_bytes(vram)
        body = 'S" build/validation/vram2.bin" R/O BIN OPEN-FILE THROW >R VRAM 131072 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW\n'
        body += '\n'.join(f'{v} VREG {i} + C!' for i, v in enumerate(regs))
        frame = 1 if 'odd' in name else 0
        body += f'\n{1 if "blink" in name else 0} BLINK-ON ! {frame} VFRAMES ! 0 VSTATUS ! 0 S2-X ! 0 S2-Y ! 0 S2-HIT !'
        body += f'\nPICTURE 108544 ERASE : DRAW {lines} 0 DO I V2-LINE LOOP ; DRAW\n' + write_file('PICTURE', 108544, f'msx2-{name}.bin')
        body += '\nCREATE OUTV 32 ALLOT VSTATUS @ OUTV ! S2-X @ OUTV 8 + ! S2-Y @ OUTV 16 + ! S2-HIT @ OUTV 24 + !\n'
        body += write_file('OUTV', 32, f'msx2-{name}-status.bin')
        msx2_forth('msx2-video', 1, body)
        actual = (OUT/f'msx2-{name}.bin').read_bytes()
        st = {'s0': 0, 'hit': 0, 'x': 0, 'y': 0}
        expected = msx2_reference(vram, regs, lines, 'blink' in name, st, frame)
        assert actual == expected, (name, next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b), None))
        got = struct.unpack('<4q', (OUT/f'msx2-{name}-status.bin').read_bytes())
        assert got == (st['s0'], st['x'], st['y'], st['hit']), (name, got, st)
        if 'spr' in name: assert st.get('overflow_seen') and st['hit'], (name, st)  # 9th sprite occurs earlier; the final line can clear its flag
    # Sprite mode 1 under the V9938: R#11 high attribute bits, doubled output and collision.
    body = r''': VW! ( value reg -- ) VREG + C! ;
0 0 VW! 66 1 VW! 6 2 VW! 0 4 VW! 128 3 VW! 0 10 VW! 0 8 VW! 7 7 VW!
2 11 VW! 54 5 VW! 7 6 VW!
VRAM 14336 + 2048 255 FILL
: ATTRS 2 0 DO 9 VRAM 65536 6912 + + I 4 * + C! 40 I + VRAM 65536 6913 + + I 4 * + C!
 0 VRAM 65536 6914 + + I 4 * + C! I 3 + VRAM 65536 6915 + + I 4 * + C! LOOP 208 VRAM 65536 6920 + + C! ;
ATTRS 31 VSTATUS ! 10 V2-LINE
PICTURE 20 512 * + 80 + C@ 3 = ASSERT PICTURE 20 512 * + 81 + C@ 3 = ASSERT
PICTURE 20 512 * + 78 + C@ 3 <> ASSERT VSTATUS @ 32 AND 32 = ASSERT
'''
    msx2_forth('msx2-sprites', 1, body)
    # Sprite mode 2 directed cases from the data book's figures: the CC=1 OR example
    # (8, 8|4=12, 8|4|2=14, 4|2=6, 2), CC=1 alone hidden, collision point X+12/Y+8 reset by
    # S#5, IC, EC, GRAPHIC7 fixed colours and GRAPHIC5 even/odd tiling.
    body = r'''VARIABLE CHECK2
: VW! ( value reg -- ) VREG + C! ;
: SREG ( n -- byte ) 15 VW! V2-STATUS@ ;
: SPR ( y x colour n -- ) { y x c n -- } y VRAM $7600 + n 4 * + C! x VRAM $7601 + n 4 * + C!
 0 VRAM $7602 + n 4 * + C! VRAM $7400 + n 16 * + 16 c FILL ;
: DOT ( x -- c ) 2* PICTURE 20 512 * + + C@ ;
: SETUP 6 0 VW! 64 1 VW! 31 2 VW! 239 5 VW! 0 11 VW! 15 6 VW! 8 8 VW! 0 7 VW! 0 9 VW! 0 23 VW!
 VRAM 131072 ERASE VRAM $7800 + 8 255 FILL 216 VRAM $7600 + 12 + C! 0 VSTATUS ! 0 S2-HIT ! 0 S2-X ! 0 S2-Y ! ;
: T-CC SETUP 9 40 8 0 SPR 9 44 68 1 SPR 9 46 66 2 SPR 10 V2-LINE
 40 DOT 8 = ASSERT 43 DOT 8 = ASSERT 44 DOT 12 = ASSERT 45 DOT 12 = ASSERT 46 DOT 14 = ASSERT
 47 DOT 14 = ASSERT 48 DOT 6 = ASSERT 51 DOT 6 = ASSERT 52 DOT 2 = ASSERT 53 DOT 2 = ASSERT 54 DOT 0= ASSERT
 VSTATUS @ 32 AND 0= ASSERT
 100 40 8 0 SPR 10 V2-LINE 44 DOT 0= ASSERT 52 DOT 0= ASSERT ;
T-CC
: T-HIT SETUP 9 40 8 0 SPR 9 44 4 1 SPR 10 V2-LINE VSTATUS @ 32 AND ASSERT 44 DOT 8 = ASSERT 48 DOT 4 = ASSERT
 3 SREG 56 = ASSERT 4 SREG 254 = ASSERT 6 SREG 252 = ASSERT 5 SREG 17 = ASSERT 3 SREG 0= ASSERT 5 SREG 0= ASSERT
 0 VSTATUS ! 9 44 36 1 SPR 10 V2-LINE VSTATUS @ 32 AND 0= ASSERT S2-HIT @ 0= ASSERT
 SETUP 9 40 136 0 SPR 10 V2-LINE 8 DOT 8 = ASSERT 15 DOT 8 = ASSERT 16 DOT 0= ASSERT 40 DOT 0= ASSERT ;
T-HIT
: T-G7 SETUP 14 0 VW! 9 40 8 0 SPR 10 V2-LINE 40 DOT 157 = ASSERT 48 DOT 0= ASSERT
 200 7 VW! 9 40 0 0 SPR 10 V2-LINE 40 DOT 0= ASSERT 32 8 VW! 10 V2-LINE 40 DOT 0= ASSERT ;
T-G7
: T-G5 SETUP 8 0 VW! 9 40 13 0 SPR 10 V2-LINE 40 DOT 3 = ASSERT PICTURE 20 512 * + 81 + C@ 1 = ASSERT ;
T-G5
\ R#13 writes restart in the on (R#12) phase, including identical writes.
: T-BLINK 0 BLINK-ON ! 0 BLINK-COUNT ! $12 13 V2-REG!
 9 0 DO BLINK-STEP LOOP BLINK-ON @ 1 = ASSERT BLINK-STEP BLINK-ON @ 0= ASSERT
 19 0 DO BLINK-STEP LOOP BLINK-ON @ 0= ASSERT BLINK-STEP BLINK-ON @ 1 = ASSERT
 $10 13 V2-REG! BLINK-STEP BLINK-ON @ 1 = ASSERT $02 13 V2-REG! BLINK-STEP BLINK-ON @ 0= ASSERT ;
T-BLINK
'''
    msx2_forth('msx2-sprites2', 1, body)

def msx2_boot_and_states():
    # C-BIOS MSX2 shows its GRAPHIC4 logo (HMMC) and then the no-cartridge text screen.
    for machine in [1, 2]:
        msx2_forth(f'msx2-boot-{machine}', machine, r''': FRAMES 0 ?DO RUN-FRAME LOOP ;
60 FRAMES V2-MODE 12 = ASSERT : NONBACK 0 108544 0 DO PICTURE I + C@ 7 VR@ 15 AND <> - LOOP ; NONBACK 1000 > ASSERT
340 FRAMES V2-MODE 0= ASSERT CMD @ 0= ASSERT''')
    run(['play.fs', '--machine', 'msx2', '--cart', 'build/fixtures/demo.rom', '--headless', '--frames', '300'], 'Frames: 300')
    for machine in ['msx2', 'msx2+']:
        b = ['play.fs', '--machine', machine, '--headless']
        base, resume, direct = (f'build/validation/{machine}-{k}.mss' for k in ['base', 'resume', 'direct'])
        run(b+['--frames', '50', '--save-on-exit', base], 'Frames: 50')
        run(b+['--frames', '20', '--load-state', base, '--save-on-exit', resume], 'Frames: 20')
        run(b+['--frames', '70', '--save-on-exit', direct], 'Frames: 70')
        assert (ROOT/resume).read_bytes() == (ROOT/direct).read_bytes(), machine
        assert (ROOT/base).read_bytes()[:8] == (b'SIGMSX03' if machine=='msx2+' else b'SIGMSX02')
    msx2_forth('msx2-same-process', 1, r''': FRAMES 0 ?DO RUN-FRAME LOOP ;
50 FRAMES S" build/validation/m2s-base.mss" MSX-SAVE 20 FRAMES S" build/validation/m2s-direct.mss" MSX-SAVE
S" build/validation/m2s-base.mss" MSX-LOAD 20 FRAMES S" build/validation/m2s-restored.mss" MSX-SAVE''')
    assert (OUT/'m2s-restored.mss').read_bytes() == (OUT/'m2s-direct.mss').read_bytes()
    # Machine byte edited (CRCs fixed up) and the other machine's files are rejected; state unchanged.
    edited = bytearray((OUT/'msx2-base.mss').read_bytes()); edited[40] = 2
    struct.pack_into('<I', edited, 36, zlib.crc32(edited[:36]))
    (OUT/'msx2-machine-edited.mss').write_bytes(edited)
    msx2_forth('msx2-reject', 2, r'''RUN-FRAME S" build/validation/m2r-before.mss" MSX-SAVE
S" build/validation/msx2-base.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/base.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/m2r-after.mss" MSX-SAVE''')
    assert (OUT/'m2r-before.mss').read_bytes() == (OUT/'m2r-after.mss').read_bytes()
    msx2_forth('msx2-machine-byte', 1, r'''S" build/validation/msx2-base.mss" MSX-LOAD
S" build/validation/msx2-machine-edited.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP''')
    forth('msx1-reject-msx2', r''': ASSERT 0= IF -1 THROW THEN ;
LOAD-CBIOS S" build/fixtures/demo.rom" LOAD-CART MSX-RESET
S" build/validation/msx2-base.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP''')

def msx2_cli():
    def reject(options):
        r = subprocess.run([args.sigma, 'play.fs', *options], cwd=ROOT, capture_output=True, text=True, encoding='utf8', errors='replace')
        text = r.stdout + r.stderr
        log.append({'args': ['play.fs', *options], 'code': r.returncode, 'output': text})
        assert r.returncode != 0 and 'Frames:' not in text, text
    for options in [['--machine'], ['--machine', 'msx3'], ['--machine', 'msx2', '--bios', 'firmware/cbios/cbios_main_msx1.rom', '--headless', '--frames', '1']]:
        reject(options)
    assert '--machine' in run(['play.fs', '--help'])


def msx2_diagnostics():
    for machine, cart, mode in [(1, 'msx2-demo', 20), (2, 'msx2plus-demo', 28)]:
        msx2_forth(cart, machine, f'''0 MAPPER ! S" build/fixtures/{cart}.rom" LOAD-CART MSX-RESET
VARIABLE SCROLL-HIGH
: FRAMES 600 0 DO RUN-FRAME 26 VR@ 32 AND IF 1 SCROLL-HIGH ! THEN LOOP ; FRAMES
V2-MODE {mode} = ASSERT ACTIVE-LINES 212 = ASSERT 1 VR@ 64 AND 0<> ASSERT
ZX-REGS @ 180 = ASSERT ZX-REGS 2 CELLS + @ 127 = ASSERT ZX-REGS 4 CELLS + @ 96 = ASSERT
''' + ('25 VR@ 27 = ASSERT SCROLL-HIGH @ 1 = ASSERT\n' if machine == 2 else ''))

try:
    generate(ROOT/'build/fixtures')
    check('YM2413 standalone native-rate presets / user edits / rhythm / reset / deterministic replay',
          lambda: opll_tests(ROOT, OUT, run))
    check('MSX2+ guest MSX-MUSIC I/O timing / 48kHz PCM / reset / mix saturation / MSX1-2 isolation',
          lambda: music_tests(ROOT, OUT, run, forth))
    check('SIGMSX03 active FM/PSG replay / pending latch and rates / legacy reset / transactional rejection',
          lambda: music_state_tests(ROOT, OUT, run))
    check('core 2075 assertions', lambda:run(['tests/core.fs'],'Core checks: 2075'))
    check('upstream Z80 default wait regression 61 assertions',lambda:run(['tests/z80-regression.fs'],'61 checks, 0 failures'))
    check('keyboard / controls / quick states / palette 29 assertions', lambda:run(['tests/input.fs'],'Input checks: 29'))
    check('normal / ASCII8 / ASCII16 / Konami bank and size coverage', mapper_tests)
    check('large MegaROM ceilings / highest banks / ZIP and auto / snapshots / rejection', lambda: large_rom_tests(ROOT, OUT, msx2_forth, run))
    check('all primary/subslot combinations / AY period zero and retrigger',additional_bus_tests)
    check('four video modes / sprites independent reference', video_tests)
    check('16 AY envelopes / PCM independent reference', audio_tests)
    check('snapshot restart / rejection / identity / ZIP / CLI', cli_states)
    check('invalid CLI / ambiguous ZIP / oversized input',rejected_cli)
    check('auto mapper / raw and ZIP / overrides / ambiguous and SCC rejection',auto_mapper_tests)
    check('MSX2/MSX2+ VDP ports / commands / mapper / RTC / F4h', msx2_port_tests)
    check('MSX2/MSX2+ CPU mapper readback / RTC masks and alarm reset / fixed clock and legacy snapshots',
          lambda: peripheral_tests(ROOT, OUT, run, msx2_forth))
    (ROOT/'build/r13-fix').mkdir(parents=True, exist_ok=True)
    check('V9938/V9958 FH pulse / IRQ / mode and scroll boundaries / snapshots 270 assertions',
          lambda: run(['tests/line-irq.fs'], 'FH checks: 270 PASS'))
    check('PAL/NTSC transitions / FH / vertical blank / PCM / snapshots and pre-PAL migration',
          lambda: (pal_tests(ROOT, OUT, msx2_forth, forth),
                   run(['tests/pal-guest.fs'], 'PAL guest checks: 8 PASS')))
    check('V9938/V9958 CPU palette/control latches / RGB history / legacy pending-write bridge',
          lambda: palette_tests(ROOT, OUT, msx2_forth, run))
    check('V9938/V9958 S#2 VR/HR / 192-line canvas / whole-line rendering boundaries',
          lambda: run(['tests/vdp-boundaries.fs'], 'R14 boundary checks: 900 PASS'))
    check('V9938/V9958 CPU cross-mode VRAM banks / full logical view / snapshots',
          lambda: bank_tests(ROOT, OUT, msx2_forth, run))
    check('V9938 twelve commands / ten logical operations / four bitmap modes', lambda: command_tests(ROOT, OUT, msx2_forth))
    check('V9938/V9958 CPU commands / measured pixels and counters / CE and TR / documented eager STOP',
          lambda: command_cpu_tests(ROOT, OUT, run))
    check('V9938 in-flight CPU transfer snapshots / STOP / CE and TR', lambda: command_state_tests(ROOT, OUT, msx2_forth))
    check('V9938/V9958 Y boundary transfer snapshots / full result counters / completed TR',
          lambda: command_boundary_states(ROOT, OUT, msx2_forth))
    check('V9938/V9958 blink restart and zero periods / EO field and pages / TEXT1-2 position / snapshots',
          lambda: display_tests(ROOT, OUT, run, msx2_forth))
    check('V9938/V9958 sprite groups / hidden collisions / physical Y / CPU status clear / pixels and snapshots',
          lambda: sprite_tests(ROOT, OUT, run, msx2_forth))
    check('V9958 measured YJK/YAE colours / scroll page boundaries and defined mask pixels',
          lambda: v9958_reference_tests(ROOT, OUT, run, msx2_forth))
    check('MSX2 TEXT1-2 / GRAPHIC1-7 / MULTICOLOR / sprite modes 1-2 / page alternation independent reference', msx2_video_tests)
    check('V9958 horizontal scroll / YJK and YAE / RGB independent reference', lambda: v9958_video_tests(ROOT, OUT, msx2_forth, lambda v, r, s: msx2_reference(v, r, lines=212, st=s), msx2_sprites2))
    check('V9958 non-bitmap commands / MSX-MUSIC slot and read ports / identification', lambda: v9958_port_tests(ROOT, OUT, msx2_forth))
    check('V9958 RGB and scroll snapshots / palette history / Stage 4 migration', lambda: v9958_state_tests(ROOT, OUT, msx2_forth))
    check('MSX2/MSX2+ C-BIOS boot / SIGMSX02-03 snapshots / machine mismatch', msx2_boot_and_states)
    check('MSX2 CLI options', msx2_cli)
    check('Japanese C-BIOS / guest IDs / state isolation / wrapper / keyboard', lambda: region_tests(ROOT, OUT, run, forth, args.sigma))
    check('MSX2/MSX2+ diagnostic ROM CPU startup / video / audio / two-page scroll', msx2_diagnostics)
finally:
    (OUT/'commands.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
    (OUT/'results.json').write_text(json.dumps(results,indent=2),encoding='utf8')
