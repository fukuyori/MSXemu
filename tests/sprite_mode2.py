"""R17 sprite pixels and CPU status sequences captured independently from openMSX."""
import base64
import importlib.util
import json
from pathlib import Path
import tempfile
import zlib


def captured_cases(root,out,run,probe,fixture,machine,suite):
    capture=Path(tempfile.mkdtemp(prefix=f'sprites-{suite}-{machine}-',dir=out))/'capture'
    probe.generate(capture,suite)
    assert json.loads((capture/'cases.json').read_text())==[c['setup'] for c in fixture['cases']]
    script=capture/'sigma.fs'
    script.write_text(script.read_text().replace('1 MACHINE !',f'{machine} MACHINE !'),encoding='utf-8')
    run([str(script.relative_to(root))],'<0>',timeout=150)
    fixed=[0,1,12,13,96,97,108,109,157,3,28,31,224,227,252,255]
    for c in fixture['cases']:
        i=c['id'];mode=c['setup']['mode']
        pixels=(capture/f'native-{i}.bin').read_bytes()
        palette=fixture['palettes']['28' if mode==28 else '12'].copy()
        if c['setup'].get('white0'):palette[0]=fixture['palettes']['12'][15]
        lut=dict(zip(fixed,palette)) if mode==28 else palette
        rgb=b''.join(bytes(lut[v]) for v in pixels)
        assert rgb==zlib.decompress(base64.b64decode(c['rgb_zlib_base64'])),(machine,c['setup']['name'],'pixels')
        actual=list((capture/f'native-status-{i}.bin').read_bytes())
        actual[:2]=[v&127 for v in actual[:2]]
        expected=c['expected_status'].copy();expected[:2]=[v&127 for v in expected[:2]]
        assert actual==expected,(machine,c['setup']['name'],actual,expected)
    return capture


def sprite_tests(root,out,run,msx2_forth):
    spec=importlib.util.spec_from_file_location('sprite_mode2_probe',root/'bench/sprite_mode2_probe.py')
    probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
    fixture=json.loads((root/'tests/sprite-mode2-reference.json').read_text(encoding='utf-8'))
    g5fixture=json.loads((root/'tests/sprite-g5-zero-reference.json').read_text(encoding='utf-8'))
    for machine in (1,2):
        capture=captured_cases(root,out,run,probe,fixture,machine,'main')
        captured_cases(root,out,run,probe,g5fixture,machine,'g5-zero')
        # Save a collision latch, restore it in the same and in another process.
        stem=f'r17-snapshot-{machine}'
        msx2_forth(stem,machine,f'''
0 MAPPER ! S" {capture.as_posix()}/poll.rom" LOAD-CART MSX-RESET
: R17-FRAMES 0 ?DO RUN-FRAME LOOP ; 600 R17-FRAMES
6 0 V2-REG! 64 1 V2-REG! 31 2 V2-REG! 236 5 V2-REG!
56 6 V2-REG! 8 8 V2-REG! 128 9 V2-REG! 2 11 V2-REG!
S" {capture.as_posix()}/seed-74.bin" R/O BIN OPEN-FILE THROW >R
VRAM 131072 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW
4 R17-FRAMES
S2-HIT @ 1 = ASSERT S2-X @ 52 = ASSERT S2-Y @ 47 = ASSERT
S" build/validation/{stem}-pending.mss" MSX-SAVE
3 R17-FRAMES S" build/validation/{stem}-direct.mss" MSX-SAVE
S" build/validation/{stem}-pending.mss" MSX-LOAD
3 R17-FRAMES S" build/validation/{stem}-restored.mss" MSX-SAVE
''')
        direct=(out/f'{stem}-direct.mss').read_bytes()
        assert direct==(out/f'{stem}-restored.mss').read_bytes()
        msx2_forth(stem+'-process',machine,f'''
0 MAPPER ! S" {capture.as_posix()}/poll.rom" LOAD-CART MSX-RESET
S" build/validation/{stem}-pending.mss" MSX-LOAD
: R17-FRAMES 3 0 DO RUN-FRAME LOOP ; R17-FRAMES
S" build/validation/{stem}-process.mss" MSX-SAVE
''')
        assert direct==(out/f'{stem}-process.mss').read_bytes()
    print('  Sprites: 254 pixel cases x both models; 252 reference statuses and 2 documented MO/LP policies per model; snapshots',flush=True)
