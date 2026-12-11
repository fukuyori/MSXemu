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
        sizes = [8192, 16384, 32768] if mapper == 0 else [65536, 131072, 262144, 524288]
        for size in sizes:
            body += f'{mapper} MAPPER ! S" build/fixtures/banks-{size}.rom" LOAD-CART MSX-RESET 20 SLOT-A ! REMAP\n'
            for window in range(4):
                expected = (window if mapper in [0,3] else window%2 if mapper==2 else 0) % (size//8192)
                body += f'{16384+window*8192} READ {expected} = ASSERT\n'
            if mapper:
                for bank in [0, 1, 7, 255]:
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
                        body += f'{bank} {register} WRITE {16384+window*8192} READ {expected} = ASSERT\n'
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
    (OUT/'oversized.rom').write_bytes(bytes(524289))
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

try:
    generate(ROOT/'build/fixtures')
    check('core 2075 assertions', lambda:run(['tests/core.fs'],'Core checks: 2075'))
    check('upstream Z80 default wait regression 61 assertions',lambda:run(['tests/z80-regression.fs'],'61 checks, 0 failures'))
    check('keyboard / controls / quick states / palette 29 assertions', lambda:run(['tests/input.fs'],'Input checks: 29'))
    check('normal / ASCII8 / ASCII16 / Konami bank and size coverage', mapper_tests)
    check('all primary/subslot combinations / AY period zero and retrigger',additional_bus_tests)
    check('four video modes / sprites independent reference', video_tests)
    check('16 AY envelopes / PCM independent reference', audio_tests)
    check('snapshot restart / rejection / identity / ZIP / CLI', cli_states)
    check('invalid CLI / ambiguous ZIP / oversized input',rejected_cli)
    check('auto mapper / raw and ZIP / overrides / ambiguous and SCC rejection',auto_mapper_tests)
finally:
    (OUT/'commands.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
    (OUT/'results.json').write_text(json.dumps(results,indent=2),encoding='utf8')
