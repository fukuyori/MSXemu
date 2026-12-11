"""Bundled firmware selection, guest-visible IDs, state identity and wrapper paths."""
import hashlib
import json
from pathlib import Path
import subprocess


def region_tests(root, out, run, forth, sigma):
    manifest = json.loads((root/'firmware/cbios/manifest.json').read_text())
    for name, info in manifest['files'].items():
        data = (root/'firmware/cbios'/name).read_bytes()
        assert len(data) == info['size'] and hashlib.sha256(data).hexdigest() == info['sha256']
    # Self-authored Z80 cartridge: report actual BIOS bytes through guest RAM.
    rom = bytearray(b'AB\x10\x40'+bytes(12))
    code = bytearray([0xf3, 0x31, 0, 0xf0])
    for address, target in [(0x2b, 0xc100), (0x2c, 0xc101), (0x2d, 0xc102)]:
        code.extend([0x3a, address, 0, 0x32, target & 255, target >> 8])
    code.extend([0x3e, 0xa5, 0x32, 3, 0xc1, 0xfb])
    loop = 0x4000+len(rom)+len(code)
    code.extend([0x76, 0xc3, loop & 255, loop >> 8])
    rom.extend(code); rom.extend(bytes(32768-len(rom)))
    cart = out/'region-probe.rom'; cart.write_bytes(rom)
    relative = str(cart.relative_to(root))
    for machine, model in enumerate(['msx1', 'msx2', 'msx2+']):
        for region, name in enumerate(['international', 'jp']):
            stem = f'region-{model}-{name}'
            base = f'build/validation/{stem}.mss'
            options = ['--machine', model, '--region', name, '--cart', relative, '--headless', '--frames', '600']
            run(['play.fs', *options, '--save-on-exit', base], 'Frames: 600')
            setup = f'{machine} MACHINE ! {region} REGION ! LOAD-CBIOS S" {relative}" LOAD-CART MSX-RESET\n'
            body = ': ASSERT 0= IF -1 THROW THEN ;\n' + setup + f'''
S" {base}" MSX-LOAD
49408 READ {0 if region else 33} = ASSERT
49409 READ {0 if region else 2} = ASSERT
49410 READ {machine} = ASSERT 49411 READ 165 = ASSERT
S" build/validation/{stem}-same.mss" MSX-SAVE
: FRAMES 20 0 DO RUN-FRAME LOOP ; FRAMES
S" build/validation/{stem}-direct.mss" MSX-SAVE
S" {base}" MSX-LOAD FRAMES
S" build/validation/{stem}-restored.mss" MSX-SAVE
0 STATE-PATH# ! STATE-DEFAULT ." PATH=" STATE-PATH STATE-PATH# @ TYPE CR
'''
            text = forth(stem, body)
            (out/f'{stem}-path.txt').write_text(next(x for x in text.splitlines() if x.startswith('PATH=')))
            assert (root/base).read_bytes() == (out/f'{stem}-same.mss').read_bytes()
            assert (out/f'{stem}-direct.mss').read_bytes() == (out/f'{stem}-restored.mss').read_bytes()
            forth(stem+'-process', setup + f'''S" {base}" MSX-LOAD
: FRAMES 20 0 DO RUN-FRAME LOOP ; FRAMES
S" build/validation/{stem}-process.mss" MSX-SAVE''')
            assert (out/f'{stem}-direct.mss').read_bytes() == (out/f'{stem}-process.mss').read_bytes()
            if region:
                forth(stem+'-reject', ': ASSERT 0= IF -1 THROW THEN ;\n' + setup + f'''
RUN-FRAME S" build/validation/{stem}-before.mss" MSX-SAVE
S" build/validation/region-{model}-international.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/{stem}-after.mss" MSX-SAVE''')
        # Reject the Japanese file from international too, once both files exist.
        forth(f'region-{model}-reverse-reject', f''': ASSERT 0= IF -1 THROW THEN ;
{machine} MACHINE ! 0 REGION ! LOAD-CBIOS S" {relative}" LOAD-CART MSX-RESET RUN-FRAME
S" build/validation/region-{model}-reverse-before.mss" MSX-SAVE
S" build/validation/region-{model}-jp.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/region-{model}-reverse-after.mss" MSX-SAVE''')
        for stem in [f'region-{model}-jp', f'region-{model}-reverse']:
            assert (out/f'{stem}-before.mss').read_bytes() == (out/f'{stem}-after.mss').read_bytes()
        assert (out/f'region-{model}-jp-path.txt').read_text() != (out/f'region-{model}-international-path.txt').read_text()
        default = f'build/validation/region-{model}-default.mss'
        run(['play.fs', '--machine', model, '--cart', relative, '--headless', '--frames', '600', '--save-on-exit', default])
        assert (root/default).read_bytes() == (out/f'region-{model}-international.mss').read_bytes()

    for options in [['--region'], ['--region', 'unknown'], ['--region', 'jp', '--bios', 'firmware/cbios/cbios_main_msx1.rom']]:
        r = subprocess.run([sigma, 'play.fs', *options, '--headless', '--frames', '1'], cwd=root, capture_output=True, text=True, encoding='utf8')
        assert r.returncode != 0 and 'Frames:' not in r.stdout
    help_text = run(['play.fs', '--help'])
    assert '--region TYPE' in help_text and 'international (default) or jp' in help_text
    # The wrapper must forward machine/region and resolve files at the caller.
    command = ['pwsh', '-NoProfile', '-File', str(root/'run.ps1'), '-Sigma', sigma, '-Machine', 'MSX2', '-Region', 'JP', '-Cart', 'region-probe.rom', '-LoadState', 'region-msx2-jp.mss', '-Headless', '-Frames', '1']
    result = subprocess.run(command, cwd=out, capture_output=True, text=True, encoding='utf8', errors='replace', timeout=30)
    (out/'region-wrapper.log').write_text(result.stdout+result.stderr, encoding='utf8')
    assert result.returncode == 0 and 'Frames: 1 ' in result.stdout, result.stdout+result.stderr
    run(['tests/region-input.fs'], 'Region input checks:')
