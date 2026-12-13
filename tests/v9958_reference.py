"""R18 measured YJK/YAE colours and defined scroll pixels from a running V9958 reference."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import zlib


def module(root,name):
    spec=importlib.util.spec_from_file_location(name,root/'bench'/(name+'.py'))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result


def reference_tests(root,out,run,msx2_forth):
    colours=json.loads((root/'tests/v9958-colour-reference.json').read_text(encoding='utf-8'))
    scrolls=json.loads((root/'tests/v9958-scroll-reference.json').read_text(encoding='utf-8'))
    colour_probe=module(root,'v9958_colour_probe');scroll_probe=module(root,'v9958_scroll_probe')
    colour=Path(tempfile.mkdtemp(prefix='r18-colour-',dir=out))/'capture';colour_probe.generate(colour)
    body='''
S" build/validation/r18-yjk-table.bin" W/O BIN CREATE-FILE THROW >R
YJK-TABLE 524288 R@ WRITE-FILE THROW R> CLOSE-FILE THROW
14 0 V2-REG! 64 1 V2-REG! 31 2 V2-REG! 6 7 V2-REG!
42 8 V2-REG! 128 9 V2-REG! 24 25 V2-REG!
: R18-ROWS 212 0 DO I RGB-PICTURE I 2048 * + YJK-ROW LOOP ;
'''
    for i in range(3):
        body+=f'''
S" {colour.as_posix()}/seed-{5+i}.bin" R/O BIN OPEN-FILE THROW >R
VRAM 131072 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW R18-ROWS
S" build/validation/r18-yae-{i}.bin" W/O BIN CREATE-FILE THROW >R
RGB-PICTURE RGB-PICTURE# R@ WRITE-FILE THROW R> CLOSE-FILE THROW
'''
    msx2_forth('r18-colour',2,body)
    assert (out/'r18-yjk-table.bin').read_bytes()==zlib.decompress(base64.b64decode(colours['tables']['yjk']['zlib_base64']))
    values=[]
    for i in range(3):
        data=struct.unpack('<108544I',(out/f'r18-yae-{i}.bin').read_bytes())
        assert data[::2]==data[1::2]
        values.extend(data[::2])
    assert struct.pack('<131072I',*values[:131072])==zlib.decompress(base64.b64decode(colours['tables']['yae']['zlib_base64']))
    scroll=Path(tempfile.mkdtemp(prefix='r18-scroll-',dir=out))/'capture';scroll_probe.generate(scroll)
    assert json.loads((scroll/'cases.json').read_text())==[c['setup'] for c in scrolls['cases']]
    run([str((scroll/'sigma.fs').relative_to(root))],'<0>',timeout=180)
    for c in scrolls['cases']:
        values=struct.unpack('<2048I',(scroll/f"native-{c['id']}.bin").read_bytes())
        actual=scroll_probe.calibrated_rows(values,c['setup'],colours['calibration'])
        assert hashlib.sha256(actual).hexdigest()==c['reference_sha256'],c
    print('  V9958 reference: 131072 YJK and 131072 YAE samples; 1280 scroll cases x 4 complete defined rows',flush=True)
