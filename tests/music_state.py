"""R25 active FM/PSG snapshots, legacy reset and transactional rejection."""
import importlib.util
from pathlib import Path
import struct
import tempfile
from state_formats import sigmsx02, crc, FM_BYTES


def music_state_tests(root, out, run):
    capture = Path(tempfile.mkdtemp(prefix='r25-', dir=out))
    spec = importlib.util.spec_from_file_location('r25_probe', root/'bench/music_probe.py')
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    probe.generate(capture/'probe', sustain=True, video=True, psg=True)
    prefix = (capture/'probe/probe.fs').read_text().split('S" '+(capture/'probe').as_posix()+'/pcm.bin"',1)[0]
    names = {name:(capture/(name+'.mss')).as_posix() for name in ['base','direct','same','process','legacy','upgraded','before','after']}
    helpers = ''': ASSERT 0= IF -1 THROW THEN ;
: FRAMES 0 ?DO RUN-FRAME LOOP ;
: SEGMENT 90 0 DO RUN-FRAME PCM PCM# @ 2* FILE @ WRITE-FILE THROW LOOP ;
: PENDING-CHECK MUSIC-ADDR @ 3 = ASSERT 0 OSLOT 15 OS@ 1 = ASSERT ;
'''
    body = f'''45 FRAMES
3 124 PORT-WRITE 86 4 OPLL-WRITE
PENDING-CHECK
S" {names['base']}" MSX-SAVE
0 125 PORT-WRITE
S" {(capture/'direct.pcm').as_posix()}" W/O BIN CREATE-FILE THROW FILE ! SEGMENT FILE @ CLOSE-FILE THROW
S" {names['direct']}" MSX-SAVE
S" {names['base']}" MSX-LOAD
PENDING-CHECK
0 125 PORT-WRITE
S" {(capture/'same.pcm').as_posix()}" W/O BIN CREATE-FILE THROW FILE ! SEGMENT FILE @ CLOSE-FILE THROW
S" {names['same']}" MSX-SAVE
'''

    def execute(name, body):
        path = capture/(name+'.fs')
        path.write_text(prefix+helpers+body+'\n.\" R25 PASS\" CR .S BYE\n', encoding='utf-8')
        run([str(path.relative_to(root))], 'R25 PASS')

    execute('same-process', body)
    # Begin with the reset-silence shortcut active, then restore playing FM.
    # A stale derived cache must never suppress the restored notes.
    execute('other-process', f'''720 MUSIC-TO
S" {names['base']}" MSX-LOAD 0 125 PORT-WRITE
S" {(capture/'process.pcm').as_posix()}" W/O BIN CREATE-FILE THROW FILE ! SEGMENT FILE @ CLOSE-FILE THROW
S" {names['process']}" MSX-SAVE''')
    saved = Path(names['base']).read_bytes()
    assert saved[:8]==b'SIGMSX03' and len(saved)==1273502
    for suffix in ['same','process']:
        assert Path(names[suffix]).read_bytes()==Path(names['direct']).read_bytes()
        assert (capture/(suffix+'.pcm')).read_bytes()==(capture/'direct.pcm').read_bytes()
    for label, setup, following in [
        ('rhythm', '''8 38 OPLL-WRITE 9 39 OPLL-WRITE 8 40 OPLL-WRITE
32 22 OPLL-WRITE 80 23 OPLL-WRITE 192 24 OPLL-WRITE
5 38 OPLL-WRITE 5 39 OPLL-WRITE 1 40 OPLL-WRITE
63 14 OPLL-WRITE 3 FRAMES 14 124 PORT-WRITE''', '32 125 PORT-WRITE'),
        ('test-mode', '9 15 OPLL-WRITE 1 FRAMES 15 124 PORT-WRITE', '0 125 PORT-WRITE'),
    ]:
        stem = (capture/label).as_posix()
        def segment(suffix):
            return f'''{following}
S" {stem}-{suffix}.pcm" W/O BIN CREATE-FILE THROW FILE ! SEGMENT FILE @ CLOSE-FILE THROW
S" {stem}-{suffix}.mss" MSX-SAVE\n'''
        execute(label+'-same', f'''45 FRAMES {setup}
S" {stem}-base.mss" MSX-SAVE\n'''+segment('direct')+f'S" {stem}-base.mss" MSX-LOAD\n'+segment('same'))
        execute(label+'-process',f'S" {stem}-base.mss" MSX-LOAD\n'+segment('process'))
        for extension in ['pcm','mss']:
            assert Path(stem+'-direct.'+extension).read_bytes()==Path(stem+'-same.'+extension).read_bytes()==Path(stem+'-process.'+extension).read_bytes(),label
    old = sigmsx02(saved)
    Path(names['legacy']).write_bytes(old)
    execute('old-fm-reset', f'''S" {names['legacy']}" MSX-LOAD
: EMPTY-FM 64 0 DO I OPLL-R@ 0= ASSERT LOOP ; EMPTY-FM
MUSIC-ADDR @ 0= ASSERT MUSIC-PREV @ 0= ASSERT MUSIC-LAST @ 0= ASSERT
MUSIC-DC @ 0= ASSERT MUSIC-DC-READY @ 0= ASSERT
MUSIC-NEXT @ CYCLES @ - 1 73 WITHIN ASSERT
S" {names['upgraded']}" MSX-SAVE''')
    assert sigmsx02(Path(names['upgraded']).read_bytes())==old
    invalid = {}

    def bad_cell(name, cell, value):
        data = bytearray(saved)
        struct.pack_into('<q',data,len(data)-FM_BYTES+cell*8,value)
        invalid[name] = crc(data)

    for cell,value in [(0,-1),(0,65536),(1,-1),(1,2**32),(2,2**32),(3,0),(3,2**23),
                       (4,2),(5,2),(6,256),(7,14),(9,-32769),(10,32768),(11,256),
                       (12,-2147483649),(12,2147483648),(13,2),(14,1),(15,1),(24,1),(127,1),(992,1),(1023,1)]:
        bad_cell(f'global-{cell}-{value}',cell,value)
    cycles = struct.unpack_from('<q',saved,64+25*8)[0]
    bad_cell('clock-past',8,cycles-1)
    bad_cell('clock-future',8,cycles+73)
    highs = [524288,1024,128,5,16,4,14,239,16,2,2,2,2,4095,4095,2,512,8,61,19,
             2,2,2,2,16,4,64,8,2,16,16,16,16,2]
    for slot in [0,17]:
        for field,high in enumerate(highs):
            bad_cell(f'slot-{slot}-field-{field}',128+slot*48+field,high)
        bad_cell(f'slot-{slot}-padding',128+slot*48+34,1)
        bad_cell(f'slot-{slot}-volume-alignment',128+slot*48+18,1)
    for offset in [14,15]:
        data=bytearray(saved)
        data[len(data)-FM_BYTES+16*8+offset]^=32
        invalid[f'register-{offset}-cache-mismatch']=crc(data)
    data=bytearray(saved);data[-1]^=1;invalid['body-crc']=data
    invalid['truncated']=saved[:-1]
    invalid['trailing']=saved+b'x'
    data=bytearray(saved);data[:8]=b'SIGMSX04';invalid['unknown-version']=crc(data)
    data=bytearray(saved);data[:8]=b'SIGMSX02';invalid['wrong-old-layout']=crc(data)
    data=bytearray(saved);data[40]=1;invalid['wrong-machine']=crc(data)
    variables=struct.unpack_from('<I',saved,24)[0];end=64+variables*8
    data=bytearray(saved[:end-32]+saved[end:]);struct.pack_into('<I',data,24,variables-4)
    invalid['unsupported-older-03']=crc(data)
    body=f'S" {names["base"]}" MSX-LOAD S" {names["before"]}" MSX-SAVE\n'
    for name,data in invalid.items():
        path=capture/(name+'.mss');path.write_bytes(data)
        body+=f'S" {path.as_posix()}" \' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP\n'
    body+=f'S" {names["after"]}" MSX-SAVE\n'
    execute('transactional-reject',body)
    assert Path(names['before']).read_bytes()==Path(names['after']).read_bytes()
    print(f'  FM states: direct/same/new PCM and full state exact; legacy reset; {len(invalid)} transactional rejects',flush=True)
