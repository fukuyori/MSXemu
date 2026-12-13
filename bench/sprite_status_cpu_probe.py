"""R17 independent CPU-only sprite status confirmation, MIT copyright 2026 fukuyori."""
from pathlib import Path
import sys,subprocess,json,argparse
sys.path.insert(0,str(Path('bench').resolve()))
from vram_address_probe import output,register,address
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
out=parser.parse_args().output;out.mkdir(parents=True,exist_ok=False)
cases=[('plain',[(39,40,2),(39,44,4)],8),('hidden',[(39,40,34),(39,40,4),(39,40,8)],8),('cc-group',[(39,40,2),(39,44,4),(39,46,72)],8),('mouse',[(39,40,2),(39,44,4)],136),('lightpen',[(39,40,2),(39,44,4)],72)]
cases += [('overflow',[(39,10+i*20,2) for i in range(10)],8)]
rom=bytearray(b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0'))
def emit(x):rom.extend(x)
for id,(name,sprites,r8) in enumerate(cases):
    emit(register(1,0)+register(0,6)+register(9,128)+register(8,r8)+address(0,True))
    emit(bytes.fromhex('010080'))
    target=0x4000+len(rom)
    emit(bytes.fromhex('afd3980b78b1c2')+target.to_bytes(2,'little'))
    for addr,data in [(30720,bytes([255])*8),(29696,b''.join(bytes([c])*16 for y,x,c in sprites)),(30208,b''.join(bytes((y,x,0,0)) for y,x,c in sprites)+bytes([216]))]:
        emit(address(addr,True))
        for value in data:emit(output(0x98,value))
    for reg,val in [(2,31),(5,239),(6,15),(7,1),(11,0),(23,0),(1,64)]:emit(register(reg,val))
    # Clear prior coordinates and flags with real IN, then wait two physical fields.
    for reg in (0,5):emit(register(15,reg)+bytes.fromhex('db99'))
    emit(register(15,2))
    for _ in range(2):
        for flag in (0,1):
            target=0x4000+len(rom)
            emit(bytes.fromhex('db99e640')+bytes([0xca if flag else 0xc2])+target.to_bytes(2,'little'))
    for k,reg in enumerate((0,0,3,4,6,5,3,4,6,5)):
        emit(register(15,reg)+bytes.fromhex('db9932')+(0xc100+id*16+k).to_bytes(2,'little'))
emit(bytes.fromhex('3ea532f0c176'))
(out/'probe.rom').write_bytes(rom+bytes(32768-len(rom)))
root=out.resolve().as_posix()
(out/'sigma.fs').write_text(f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/probe.rom" LOAD-CART MSX-RESET
: R17-BOOT 600 0 DO RUN-FRAME LOOP ; R17-BOOT
CREATE RESULT 96 ALLOT : COPY 96 0 DO 49408 I + READ RESULT I + C! LOOP ; COPY
S" {root}/native.bin" W/O BIN CREATE-FILE THROW >R RESULT 96 R@ WRITE-FILE THROW R> CLOSE-FILE THROW
49648 READ . CR .S BYE
''',encoding='utf-8')
(out/'reference.tcl').write_text('''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
after time 10 {set f [open {ROOT/reference.bin} wb];fconfigure $f -translation binary;puts -nonewline $f [debug read_block memory 49408 96];close $f;set f [open {ROOT/complete.txt} w];puts $f [debug read memory 49648];close $f;exit}
set power on
'''.replace('ROOT',root))
commands=[['build/tools/openmsx-22.0/openmsx.exe','-machine','R07_MSX2','-cart',str(out/'probe.rom'),'-script',str(out/'reference.tcl')],['C:/Program Files/FORTH Sigma/sigma.exe',str(out/'sigma.fs')]]
for i,cmd in enumerate(commands):
    p=subprocess.run(cmd,capture_output=True,timeout=60);(out/f'run-{i}.log').write_bytes(p.stdout+p.stderr);assert p.returncode==0
a,b=(out/'native.bin').read_bytes(),(out/'reference.bin').read_bytes()
result=[{'case':name,'native':list(a[i*16:i*16+10]),'reference':list(b[i*16:i*16+10])} for i,(name,_,_) in enumerate(cases)]
(out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
