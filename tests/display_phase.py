"""R16 frame sequences observed with paced reference rendering and data-book timing."""
import importlib.util
import json
from pathlib import Path
import tempfile


def eo_checks(capture, r9):
    return f'''
0 MAPPER ! S" {capture.as_posix()}/poll.rom" LOAD-CART MSX-RESET
: FRAMES 0 ?DO RUN-FRAME LOOP ; 600 FRAMES
{r9} 9 V2-REG! 3 FRAMES
VARIABLE R16-BASE VARIABLE R16-ODD
V2-EPOCH @ R16-BASE ! VFRAMES @ 1 AND 2* R16-ODD !
17 13 V2-REG!
R16-BASE @ ACTIVE-LINES LINE-TICKS * + DUP CYCLES ! DEVICES-TO
BLINK-COUNT @ 0= ASSERT
R16-BASE @ V2-TOTAL @ V2-TOP @ - LINE-TICKS * + 1- DUP CYCLES ! DEVICES-TO
2 15 V2-REG! V2-STATUS@ 2 AND R16-ODD @ = ASSERT BLINK-COUNT @ 0= ASSERT
CYCLES @ 1+ DUP CYCLES ! DEVICES-TO
V2-STATUS@ 2 AND R16-ODD @ 2 XOR = ASSERT BLINK-COUNT @ 1 = ASSERT
R16-BASE @ FRAME-LINES LINE-TICKS * + DUP CYCLES ! DEVICES-TO
V2-STATUS@ 2 AND R16-ODD @ 2 XOR = ASSERT BLINK-COUNT @ 1 = ASSERT
VDRAW @ 32 INVERT AND VDRAW ! 0 BLINK-COUNT !
V2-EPOCH @ R16-BASE !
R16-BASE @ ACTIVE-LINES LINE-TICKS * + DUP CYCLES ! DEVICES-TO
BLINK-COUNT @ 1 = ASSERT
R16-BASE @ V2-TOTAL @ V2-TOP @ - LINE-TICKS * + DUP CYCLES ! DEVICES-TO
BLINK-COUNT @ 1 = ASSERT VDRAW @ 32 AND 0= ASSERT
17 13 V2-REG! VDRAW @ 32 AND 32 = ASSERT BLINK-COUNT @ 0= ASSERT BLINK-ON @ 1 = ASSERT
'''


def display_tests(root, out, run, msx2_forth):
    spec=importlib.util.spec_from_file_location('display_probe',root/'bench/display_phase_probe.py')
    probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
    for machine in (1,2):
        for pal in (False,True):
            capture=Path(tempfile.mkdtemp(prefix=f'display-{machine}-{int(pal)}-',dir=out))/'capture'
            probe.generate(capture,pal)
            script=capture/'sigma.fs'
            s=script.read_text().replace('1 MACHINE !',f'{machine} MACHINE !')
            r9=130 if pal else 128
            stem=f'display-state-{machine}-{int(pal)}'
            state=f'''
6 0 V2-REG! 64 1 V2-REG! 63 2 V2-REG! {r9} 9 V2-REG!
VRAM 32768 34 FILL VRAM 32768 + 32768 102 FILL
18 13 V2-REG! 3 FRAMES
: CHECK-PHASE BLINK-ON @ 1 <> BLINK-COUNT @ 3 <> OR IF -1 THROW THEN ; CHECK-PHASE
S" build/validation/{stem}-pending.mss" MSX-SAVE
27 FRAMES S" build/validation/{stem}-direct.mss" MSX-SAVE
S" build/validation/{stem}-pending.mss" MSX-LOAD
27 FRAMES S" build/validation/{stem}-restored.mss" MSX-SAVE
'''
            script.write_text(s.replace('.S BYE',state+'.S BYE'),encoding='utf-8')
            output=run([str(script.relative_to(root))])
            rows=[list(map(int,line.split())) for line in output.splitlines() if line.strip() and line.strip()!='<0>']
            for ident,c in enumerate(json.loads((capture/'cases.json').read_text())):
                data=[r for r in rows if r[0]==ident]
                assert len(data)==c['frames']
                if c['kind']=='blink':
                    on,off=c['r13']//16*10,c['r13']%16*10
                    expected=[6 if on==0 else 2 if off==0 or i%(on+off)<on else 6 for i in range(c['frames'])]
                    assert [r[3] for r in data]==expected,(machine,pal,ident)
                elif c['kind']=='eo':
                    assert all(r[3]==(2 if r[2]%2==0 else 6) and r[4]==(r[2]%2)*2 for r in data)
            for kind in ('text','text1'):
                assert (capture/f'native-{kind}.bin').read_bytes()==bytes([1])*18+bytes([15])*480+bytes([1])*14
            direct=(out/f'{stem}-direct.mss').read_bytes()
            assert direct==(out/f'{stem}-restored.mss').read_bytes()
            msx2_forth(stem+'-process',machine,f'''
0 MAPPER ! S" {capture.as_posix()}/poll.rom" LOAD-CART MSX-RESET
S" build/validation/{stem}-pending.mss" MSX-LOAD
: FINISH 27 0 DO RUN-FRAME LOOP ; FINISH
S" build/validation/{stem}-process.mss" MSX-SAVE
''')
            assert direct==(out/f'{stem}-process.mss').read_bytes()
            # EO changes at the physical field boundary, before next active origin.
            msx2_forth(stem+'-eo',machine,eo_checks(capture,r9))
            body=''
            for reg,odd4,even4,odd6 in ((31,0,0,0),(63,32768,0,65536),(95,65536,65536,0),(127,98304,65536,65536)):
                body+=f'{reg} 2 V2-REG!\n'
                for blink in (0,1):
                    body+=f'0 9 V2-REG! {blink} BLINK-ON ! PAGE4 {even4 if blink else odd4} = ASSERT PAGE6 {0 if blink else odd6} = ASSERT\n'
                    for parity in (0,1):
                        body+=f'4 9 V2-REG! {parity} VFRAMES ! PAGE4 {even4 if parity==0 else odd4} = ASSERT PAGE6 {0 if parity==0 else odd6} = ASSERT\n'
            msx2_forth(stem+'-pages',machine,body)
    print('  Display phases: both machines x NTSC/PAL; blink, EO, TEXT1/2, snapshot restart',flush=True)
