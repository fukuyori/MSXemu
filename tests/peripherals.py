"""R19 CPU readback, documented masks and fixed-clock snapshot lifecycle."""
import base64
import importlib.util
import json
from pathlib import Path
import tempfile


def peripheral_tests(root,out,run,msx2_forth):
    fixture=json.loads((root/'tests/peripheral-reference.json').read_text(encoding='utf-8'))
    expected=base64.b64decode(fixture['expected_native_base64'])
    reference=base64.b64decode(fixture['observed_reference_base64'])
    assert sum(expected[i]!=reference[i] for i in range(len(expected)))==67
    spec=importlib.util.spec_from_file_location('peripheral_probe',root/'bench/peripheral_probe.py')
    probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
    for machine in (1,2):
        capture=Path(tempfile.mkdtemp(prefix=f'r19-{machine}-',dir=out))/'capture';probe.generate(capture)
        assert json.loads((capture/'cases.json').read_text())==fixture['cases']
        script=capture/'sigma.fs';script.write_text(script.read_text().replace('1 MACHINE !',f'{machine} MACHINE !'),encoding='utf-8')
        run([str(script.relative_to(root))],'Cases: 2050')
        actual=(capture/'native.bin').read_bytes();assert len(actual)==len(expected)
        assert actual==expected,[(i,fixture['cases'][i],a,expected[i]) for i,a in enumerate(actual) if a!=expected[i]][:5]
        rom=b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0db99c31440')
        (capture/'idle.rom').write_bytes(rom+bytes(32768-len(rom)))
        stem=f'r19-lifecycle-{machine}'
        msx2_forth(stem,machine,f'''
: R19-ZERO 64 0 DO RTC I + C@ 0= ASSERT LOOP RTC-SEL @ 0= ASSERT ; R19-ZERO
252 PORT-READ 227 = ASSERT 253 PORT-READ 226 = ASSERT
254 PORT-READ 225 = ASSERT 255 PORT-READ 224 = ASSERT 180 PORT-READ 255 = ASSERT
0 MAPPER ! S" {capture.as_posix()}/idle.rom" LOAD-CART MSX-RESET
: R19-FRAMES 0 ?DO RUN-FRAME LOOP ; 600 R19-FRAMES
13 180 PORT-WRITE 0 181 PORT-WRITE 0 180 PORT-WRITE 5 181 PORT-WRITE
1 180 PORT-WRITE 3 181 PORT-WRITE 13 180 PORT-WRITE 8 181 PORT-WRITE
0 180 PORT-WRITE 181 PORT-READ 245 = ASSERT 120 R19-FRAMES
181 PORT-READ 245 = ASSERT
13 180 PORT-WRITE 2 181 PORT-WRITE 4 180 PORT-WRITE 10 181 PORT-WRITE
13 180 PORT-WRITE 3 181 PORT-WRITE 4 180 PORT-WRITE 11 181 PORT-WRITE
13 180 PORT-WRITE 0 181 PORT-WRITE
15 RTC 1+ C! 15 RTC 16 + C! 15 RTC 27 + C!
S" build/validation/{stem}-pending.mss" MSX-SAVE
S" build/validation/{stem}-pending.mss" MSX-LOAD
S" build/validation/{stem}-roundtrip.mss" MSX-SAVE
5 R19-FRAMES S" build/validation/{stem}-direct.mss" MSX-SAVE
S" build/validation/{stem}-pending.mss" MSX-LOAD
5 R19-FRAMES S" build/validation/{stem}-restored.mss" MSX-SAVE
1 180 PORT-WRITE 181 PORT-READ 247 = ASSERT
13 180 PORT-WRITE 1 181 PORT-WRITE 0 180 PORT-WRITE 181 PORT-READ 240 = ASSERT
11 180 PORT-WRITE 181 PORT-READ 243 = ASSERT
RTC 1+ C@ 15 = ASSERT RTC 16 + C@ 15 = ASSERT RTC 27 + C@ 15 = ASSERT
13 180 PORT-WRITE 2 181 PORT-WRITE 4 180 PORT-WRITE 181 PORT-READ 250 = ASSERT
13 180 PORT-WRITE 3 181 PORT-WRITE 4 180 PORT-WRITE 181 PORT-READ 251 = ASSERT
MSX-RESET R19-ZERO
''')
        assert (out/f'{stem}-pending.mss').read_bytes()==(out/f'{stem}-roundtrip.mss').read_bytes()
        direct=(out/f'{stem}-direct.mss').read_bytes();assert direct==(out/f'{stem}-restored.mss').read_bytes()
        msx2_forth(stem+'-process',machine,f'''
0 MAPPER ! S" {capture.as_posix()}/idle.rom" LOAD-CART MSX-RESET
: R19-ZERO 64 0 DO RTC I + C@ 0= ASSERT LOOP ; R19-ZERO
S" build/validation/{stem}-pending.mss" MSX-LOAD
: R19-FRAMES 5 0 DO RUN-FRAME LOOP ; R19-FRAMES
S" build/validation/{stem}-process.mss" MSX-SAVE
''')
        assert direct==(out/f'{stem}-process.mss').read_bytes()
    print('  Peripherals: both models x 1983 reference cases + 67 explicit invalid-BCD policies; fixed clock, cold reset and same/new-process snapshots',flush=True)
