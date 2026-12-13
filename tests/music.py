"""R24 guest OUT traces and independent 48kHz FM timing/mix fixture."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile


def music_tests(root, out, run, forth):
    fixture = json.loads((root/'tests/music-reference.json').read_text(encoding='utf-8'))
    spec = importlib.util.spec_from_file_location('music_probe', root/'bench/music_probe.py')
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    capture = Path(tempfile.mkdtemp(prefix='r24-', dir=out))
    for machine in [0, 1, 2]:
        dest = capture/str(machine)
        probe.generate(dest, machine, fixture['frames'])
        assert hashlib.sha256((dest/'probe.rom').read_bytes()).hexdigest() == fixture['rom_sha256']
        run([str((dest/'probe.fs').relative_to(root))], 'MUSIC probe: 96')
        events = [list(e) for e in struct.iter_unpack('<qqq', (dest/'events.bin').read_bytes())]
        assert events == fixture['events'], machine
        pcm = (dest/'pcm.bin').read_bytes()
        assert len(pcm) == fixture['samples']*2
        if machine == 2:
            assert hashlib.sha256(pcm).hexdigest() == fixture['pcm_sha256']
        else:
            assert pcm == bytes(len(pcm)), machine
    forth('r24-reset-and-clipping', '''
: ASSERT 0= IF -1 THROW THEN ;
30000 10000 MUSIC-MIX 32767 = ASSERT -30000 -10000 MUSIC-MIX -32768 = ASSERT
30000 -10000 MUSIC-MIX 20000 = ASSERT -30000 10000 MUSIC-MIX -20000 = ASSERT
32767 0 MUSIC-MIX 32767 = ASSERT -32768 0 MUSIC-MIX -32768 = ASSERT
2 MACHINE ! LOAD-CBIOS MSX-RESET
0 124 PORT-WRITE 241 125 PORT-WRITE 0 OPLL-R@ 241 = ASSERT
255 124 PORT-WRITE 42 125 PORT-WRITE 0 OPLL-R@ 241 = ASSERT
124 PORT-READ 255 = ASSERT 125 PORT-READ 255 = ASSERT
MSX-RESET 0 OPLL-R@ 0= ASSERT MUSIC-ADDR @ 0= ASSERT MUSIC-NEXT @ 0= ASSERT
MUSIC-DC @ 0= ASSERT MUSIC-DC-READY @ 0= ASSERT
''')
