"""R14 CPU cross-mode reads and the full 128 KiB logical snapshot view."""
import importlib.util
from pathlib import Path
import random
import tempfile


def bank_tests(root, out, msx2_forth, run):
    spec = importlib.util.spec_from_file_location('address_probe', root/'bench/vram_address_probe.py')
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    # Independently measured CPU results, also checked against the reference ROM.
    expected = bytes([17, 34, 51, 68, 85, 102, 119, 136]
                     + [17, 85, 34, 102, 51, 119, 68, 136]*2
                     + [17, 34, 51, 68, 85, 102, 119, 136] + [153, 170])
    seed = random.Random(1408).randbytes(131072)
    (out/'bank-seed.bin').write_bytes(seed)
    interleaved = bytes(seed[(i >> 1) | ((i & 1) << 16)] for i in range(131072))
    for machine in (1, 2):
        capture = Path(tempfile.mkdtemp(prefix=f'vram-cpu-{machine}-', dir=out))/'capture'
        probe.generate(capture)
        script = capture/'sigma.fs'
        script.write_text(script.read_text().replace('1 MACHINE !', f'{machine} MACHINE !'), encoding='utf-8')
        text = run([str(script.relative_to(root))], 'Done: 165')
        assert '<0>' in text and (capture/'native.bin').read_bytes() == expected
        name = f'vram-view-{machine}'
        setup = r'''
: VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
: DUMP-VRAM ( addr len -- ) W/O BIN CREATE-FILE THROW >R
 VRAM 131072 R@ WRITE-FILE THROW R> CLOSE-FILE THROW ;
'''
        msx2_forth(name, machine, setup + fr'''
MSX-RESET 1 CYCLES ! 1 DEVICES-TO 6 0 VW! 64 1 VW!
S" build/validation/bank-seed.bin" R/O BIN OPEN-FILE THROW >R
VRAM 131072 R@ READ-FILE THROW 131072 = ASSERT R> CLOSE-FILE THROW
10 0 VW! S" build/validation/{name}-g6.bin" DUMP-VRAM
14 0 VW! S" build/validation/{name}-g7.bin" DUMP-VRAM
S" build/validation/{name}-g7.mss" MSX-SAVE
6 0 VW! S" build/validation/{name}-g4.bin" DUMP-VRAM
S" build/validation/{name}-g7.mss" MSX-LOAD
S" build/validation/{name}-restored.bin" DUMP-VRAM
6 0 VW! S" build/validation/{name}-restored-g4.bin" DUMP-VRAM
\ R#1 can also enter/leave the interleaved modes via the text mode bit.
14 0 VW! 80 1 VW! S" build/validation/{name}-text.bin" DUMP-VRAM
64 1 VW! S" build/validation/{name}-r1-g7.bin" DUMP-VRAM
''')
        for suffix in ('g6', 'g7', 'restored', 'r1-g7'):
            assert (out/f'{name}-{suffix}.bin').read_bytes() == interleaved, (machine, suffix)
        for suffix in ('g4', 'restored-g4', 'text'):
            assert (out/f'{name}-{suffix}.bin').read_bytes() == seed, (machine, suffix)
        assert (out/f'{name}-g7.mss').stat().st_size == 1265310+(8192 if machine==2 else 0)
        msx2_forth(name+'-process', machine, setup + fr'''
S" build/validation/{name}-g7.mss" MSX-LOAD
S" build/validation/{name}-process.bin" DUMP-VRAM
6 0 VW! S" build/validation/{name}-process-g4.bin" DUMP-VRAM
''')
        assert (out/f'{name}-process.bin').read_bytes() == interleaved
        assert (out/f'{name}-process-g4.bin').read_bytes() == seed
