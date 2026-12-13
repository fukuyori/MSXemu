"""R15 transfer snapshots across Y=1023/0 and early upward termination."""
import os
from pathlib import Path
import subprocess


def boundary_states(root, out, msx2_forth):
    count = 0
    for machine in (1, 2):
        for mode in (12, 28):
            for cmd in (10, 11, 15):
                name = f'command-boundary-{machine}-{mode}-{cmd}'
                reg = 34 if cmd == 10 else 38
                finish = 'COLOR@ DROP COLOR@ DROP' if cmd == 10 else '52 44 V2-REG!'
                final_tr = 0 if cmd == 10 else 1
                definitions = f'''
: SETUP-BOUNDARY ( y -- )
 MSX-RESET 1 CYCLES ! 1 DEVICES-TO
 {mode//2} 0 V2-REG! 64 1 V2-REG! 128 9 V2-REG! V2-TIMING-RESET
 DUP 34 R16! 38 R16!
 {8//(4 if mode==12 else 8) if cmd==15 else 1} 40 R16! 2 42 R16!
 165 44 V2-REG! {cmd*16} 46 V2-REG! ;
: FINISH-BOUNDARY {finish}
 CMD @ 0= ASSERT {reg} R16@ 1025 = ASSERT 42 R16@ 0= ASSERT
 CMD-Y @ 1 = ASSERT CMD-TR @ {final_tr} = ASSERT ;
'''
                msx2_forth(name, machine, definitions + fr'''
1023 SETUP-BOUNDARY
CMD @ {cmd} = ASSERT {reg} R16@ 1024 = ASSERT
CMD-Y @ 0= ASSERT 42 R16@ 1 = ASSERT CMD-TR @ 1 = ASSERT
S" build/validation/{name}-pending.mss" MSX-SAVE
FINISH-BOUNDARY S" build/validation/{name}-direct.mss" MSX-SAVE
S" build/validation/{name}-pending.mss" MSX-LOAD
{reg} R16@ 1024 = ASSERT FINISH-BOUNDARY
S" build/validation/{name}-restored.mss" MSX-SAVE
0 SETUP-BOUNDARY
\ Set DIY before starting the new upward command.
0 46 V2-REG! 0 34 R16! 0 38 R16! 2 42 R16! 8 45 V2-REG!
{cmd*16} 46 V2-REG!
CMD @ 0= ASSERT {reg} R16@ 65535 = ASSERT 42 R16@ 1 = ASSERT
CMD-TR @ 1 = ASSERT
S" build/validation/{name}-up.mss" MSX-SAVE
S" build/validation/{name}-pending.mss" MSX-LOAD
0 46 V2-REG! CMD @ 0= ASSERT CMD-TR @ 1 = ASSERT
0 VRAM 131072 CRC32 >R 123 44 V2-REG!
0 VRAM 131072 CRC32 R> = ASSERT
COLOR@ 123 = ASSERT CMD-TR @ 0= ASSERT
''')
                msx2_forth(name+'-process', machine, definitions + f'''
S" build/validation/{name}-pending.mss" MSX-LOAD FINISH-BOUNDARY
S" build/validation/{name}-process.mss" MSX-SAVE
S" build/validation/{name}-up.mss" MSX-LOAD
CMD @ 0= ASSERT {reg} R16@ 65535 = ASSERT 42 R16@ 1 = ASSERT CMD-TR @ 1 = ASSERT
S" build/validation/{name}-up-process.mss" MSX-SAVE
''')
                direct = (out/f'{name}-direct.mss').read_bytes()
                for suffix in ('restored', 'process'):
                    assert (out/f'{name}-{suffix}.mss').read_bytes() == direct
                assert (out/f'{name}-up-process.mss').read_bytes() == (out/f'{name}-up.mss').read_bytes()
                count += 1
    print(f'R15 command boundary snapshots: {count} cases PASS', flush=True)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    out = root/'build/validation'
    out.mkdir(parents=True, exist_ok=True)
    def msx2_forth(name, machine, body):
        path = out/(name+'.fs')
        path.write_text(f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
{machine} MACHINE ! LOAD-CBIOS MSX-RESET
: ASSERT 0= IF -1 THROW THEN ;
'''+body+'\n." PASS" CR .S BYE\n', encoding='utf-8')
        result = subprocess.run([os.environ.get('SIGMA',r'C:\Program Files\FORTH Sigma\sigma.exe'),str(path)],
                                cwd=root,capture_output=True,encoding='utf-8',errors='replace',timeout=60)
        assert result.returncode == 0 and 'PASS' in result.stdout, result.stdout+result.stderr
    boundary_states(root,out,msx2_forth)
