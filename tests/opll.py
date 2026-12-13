"""R23 native-rate register traces, independent reference hashes and replay."""
import hashlib
import json
from pathlib import Path
import tempfile


def opll_tests(root, out, run):
    fixture = json.loads((root/'tests/opll-reference.json').read_text(encoding='utf-8'))
    capture = Path(tempfile.mkdtemp(prefix='r23-', dir=out))
    script = '''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
CREATE R23-BUFFER 50000 ALLOT VARIABLE R23-FILE
: GEN DUP 0 DO OPLL-TICK R23-BUFFER I 2* + ZX-LE! LOOP
 R23-BUFFER SWAP 2* R23-FILE @ WRITE-FILE THROW ;
'''
    for case in fixture['cases']:
        path = (capture/(case['name']+'.pcm')).as_posix()
        script += f'S" {path}" W/O BIN CREATE-FILE THROW R23-FILE !\n'
        for count, reg, value in case['events']:
            if reg == -2:
                script += 'OPLL-RESET\n'
            elif reg >= 0:
                script += f'{value} {reg} OPLL-WRITE\n'
            if count:
                if not 0 < count <= 25000: raise ValueError('Invalid fixture block')
                script += f'{count} GEN\n'
        script += 'R23-FILE @ CLOSE-FILE THROW\n'
        state = (capture/(case['name']+'.state')).as_posix()
        script += f'S" {state}" W/O BIN CREATE-FILE THROW R23-FILE !\n'
        script += 'OPLL-STATE OPLL-STATE# R23-FILE @ WRITE-FILE THROW R23-FILE @ CLOSE-FILE THROW\n'
    script += f'." OPLL cases: {len(fixture["cases"])}" CR .S BYE\n'
    path = capture/'run.fs'
    path.write_text(script, encoding='utf-8')
    first = None
    for _ in range(2):
        run([str(path.relative_to(root))], f'OPLL cases: {len(fixture["cases"])}')
        current = {}
        for case in fixture['cases']:
            data = (capture/(case['name']+'.pcm')).read_bytes()
            assert len(data) == sum(e[0] for e in case['events'])*2
            digest = hashlib.sha256(data).hexdigest()
            assert digest == case['expected_sha256'], case['name']
            if digest != case['unmodified_reference_sha256']:
                assert case['name'] == 'rhythm-switch-live'
                assert case['comparison'] == 'transition-stale-output-control'
            current[case['name']] = (digest, hashlib.sha256((capture/(case['name']+'.state')).read_bytes()).hexdigest())
        if first is not None: assert current == first
        first = current
    # Exercise the exact-reset shortcut and its invalidation against the full
    # tick path. Include quiet clocks, TEST, key-on and a second reset.
    for slow in [False, True]:
        name = 'quiet-full' if slow else 'quiet-fast'
        pcm = (capture/(name+'.pcm')).as_posix()
        state = (capture/(name+'.state')).as_posix()
        path = capture/(name+'.fs')
        path.write_text('''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
CREATE BUFFER 50000 ALLOT VARIABLE FILE
: GEN 0 DO '''+('-1 OPLL-ZERO-CACHE ! ' if slow else '')+'''OPLL-TICK BUFFER I 2* + ZX-LE! LOOP
 BUFFER 24000 FILE @ WRITE-FILE THROW ;
'''+f'''S" {pcm}" W/O BIN CREATE-FILE THROW FILE !
OPLL-RESET 12000 GEN
9 15 OPLL-WRITE 12000 GEN 0 15 OPLL-WRITE
241 0 OPLL-WRITE 241 1 OPLL-WRITE 240 4 OPLL-WRITE 240 5 OPLL-WRITE
34 16 OPLL-WRITE 25 32 OPLL-WRITE 12000 GEN
OPLL-RESET 12000 GEN FILE @ CLOSE-FILE THROW
S" {state}" W/O BIN CREATE-FILE THROW FILE !
OPLL-STATE OPLL-STATE# FILE @ WRITE-FILE THROW FILE @ CLOSE-FILE THROW
." QUIET PASS" CR .S BYE
''', encoding='utf-8')
        run([str(path.relative_to(root))], 'QUIET PASS')
    for suffix in ['pcm', 'state']:
        assert (capture/('quiet-fast.'+suffix)).read_bytes() == (capture/('quiet-full.'+suffix)).read_bytes()
