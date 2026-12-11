"""Mapper-specific size ceilings, highest banks, ZIP/auto and snapshot identity."""
import struct
import zipfile
import zlib


def large_rom_tests(root, out, msx2_forth, run):
    maxima = [(1, 'ascii8', 2097152), (2, 'ascii16', 4194304), (3, 'konami', 2097152)]
    # Reject at both the global and mapper-specific boundaries, including ZIP metadata.
    rejected = [('too-large', 4194305), ('non-power-two', 3145728)]
    for name, size in rejected:
        (out/f'{name}.rom').write_bytes(bytes(size))
    (out/'too-small.rom').write_bytes(bytes(8191))
    for kind, name, size in maxima:
        raw = f'build/fixtures/banks-{size}.rom'
        packed = f'build/validation/large-{name}.zip'
        with zipfile.ZipFile(root/packed, 'w', zipfile.ZIP_DEFLATED) as z:
            z.write(root/raw, 'nested/GAME.ROM')
            z.writestr('manual.txt', 'Generated diagnostic fixture, MIT.')
        for machine in [0, 1, 2]:
            # Each highest 8 KiB chunk has a 16-bit identifier in its first two bytes.
            # This detects accidental 2 MiB wrapping in 4 MiB ASCII16 cartridges.
            top = size//8192-1
            setup = f'{kind} MAPPER ! S" {raw}" LOAD-CART MSX-RESET RUN-FRAME 20 SLOT-A ! REMAP\n'
            switch = '255 24576 WRITE 255 28672 WRITE' if kind == 2 else '255 24576 WRITE 255 26624 WRITE 255 28672 WRITE 255 30720 WRITE' if kind == 1 else '255 24576 WRITE 255 32768 WRITE 255 40960 WRITE'
            addresses = [16384, 24576, 32768, 40960] if kind != 3 else [24576, 32768, 40960]
            verify = ''
            for address in addresses:
                bank = top-1 if kind == 2 and address % 16384 == 0 else top
                verify += f'{address} READ {bank & 255} = ASSERT {address+1} READ {bank >> 8} = ASSERT\n'
            stem = f'large-{name}-{machine}'
            msx2_forth(stem, machine, setup + f'''
{switch}
{verify}
S" build/validation/{stem}-base.mss" MSX-SAVE
0 24576 WRITE 0 28672 WRITE
S" build/validation/{stem}-base.mss" MSX-LOAD
{verify}
S" build/validation/{stem}-same.mss" MSX-SAVE
S" {packed}" LOAD-CART MSX-RESET RUN-FRAME 20 SLOT-A ! REMAP
{switch}
{verify}
S" build/validation/{stem}-zip.mss" MSX-SAVE
''')
            msx2_forth(stem+'-process', machine, setup + f'''
S" build/validation/{stem}-base.mss" MSX-LOAD
{verify}
S" build/validation/{stem}-process.mss" MSX-SAVE
''')
            reference = (out/f'{stem}-base.mss').read_bytes()
            for suffix in ['same', 'zip', 'process']:
                assert reference == (out/f'{stem}-{suffix}.mss').read_bytes(), (stem, suffix)
        # Large raw and ZIP inputs share the conservative mapper detector.
        content = bytearray((root/raw).read_bytes())
        targets = [0x6800, 0x7800]*4 if kind == 1 else [0x6000, 0x7000]*4 if kind == 2 else [0x8000, 0xa000]*4
        content[64:64+3*len(targets)] = b''.join(bytes([0x32, a & 255, a >> 8]) for a in targets)
        path = f'build/validation/large-auto-{name}.rom'; (root/path).write_bytes(content)
        zipped = f'build/validation/large-auto-{name}.zip'
        with zipfile.ZipFile(root/zipped, 'w', zipfile.ZIP_DEFLATED) as z: z.writestr('GAME.MX1', content)
        msx2_forth('large-auto-'+name, 1, f'''TRUE MAPPER-AUTO !
S" {path}" LOAD-CART CART# @ {size} = ASSERT MAPPER @ {kind} = ASSERT
S" {zipped}" LOAD-CART CART# @ {size} = ASSERT MAPPER @ {kind} = ASSERT
''')

    body = r'''0 MAPPER ! S" build/fixtures/demo.rom" LOAD-CART MSX-RESET RUN-FRAME
VARIABLE OLD-CART CART @ OLD-CART !
S" build/validation/large-before-reject.mss" MSX-SAVE
'''
    bad = [('build/validation/too-small.rom', 1), ('build/validation/too-large.rom', 2),
           ('build/validation/non-power-two.rom', 2), ('build/fixtures/banks-65536.rom', 0),
           ('build/fixtures/banks-4194304.rom', 1), ('build/fixtures/banks-4194304.rom', 3)]
    for path, kind in bad:
        # LOAD-CART must preserve the previously loaded ROM and resolved mapper.
        # Explicit mapper selection is caller state, so restore it before comparison.
        body += f'{kind} MAPPER ! S" {path}" \' LOAD-CART CATCH DUP -4700 = ASSERT DROP 2DROP\n'
        body += 'CART @ OLD-CART @ = ASSERT CART# @ 32768 = ASSERT 0 MAPPER !\n'
    body += 'S" build/validation/large-after-reject.mss" MSX-SAVE\n'
    msx2_forth('large-rejections', 1, body)
    assert (out/'large-before-reject.mss').read_bytes() == (out/'large-after-reject.mss').read_bytes()
    # ZIP size checks happen before expansion and before replacement of an existing ROM.
    with zipfile.ZipFile(out/'large-invalid.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('GAME.ROM', bytes(4194305))
    oversized_guess = bytearray((out/'large-auto-ascii16.rom').read_bytes())
    targets = [0x6800, 0x7800]*4
    oversized_guess[64:88] = b''.join(bytes([0x32, a & 255, a >> 8]) for a in targets)
    (out/'large-auto-too-big.rom').write_bytes(oversized_guess)
    msx2_forth('large-zip-reject', 1, r'''2 MAPPER ! S" build/fixtures/banks-4194304.rom" LOAD-CART
VARIABLE OLD-CART CART @ OLD-CART !
S" build/validation/large-invalid.zip" ' LOAD-CART CATCH DUP -4700 = ASSERT DROP 2DROP
CART @ OLD-CART @ = ASSERT CART# @ 4194304 = ASSERT MAPPER @ 2 = ASSERT''')
    msx2_forth('large-auto-limit-reject', 1, r'''0 MAPPER ! S" build/fixtures/demo.rom" LOAD-CART
VARIABLE OLD-CART CART @ OLD-CART ! TRUE MAPPER-AUTO !
S" build/validation/large-auto-too-big.rom" ' LOAD-CART CATCH DUP -4700 = ASSERT DROP 2DROP
CART @ OLD-CART @ = ASSERT CART# @ 32768 = ASSERT MAPPER @ 0= ASSERT''')
    for kind in [1, 3]:
        msx2_forth(f'large-zip-limit-{kind}', 1, f'''{kind} MAPPER ! S" build/fixtures/demo.rom" LOAD-CART
VARIABLE OLD-CART CART @ OLD-CART !
S" build/validation/large-ascii16.zip" ' LOAD-CART CATCH DUP -4700 = ASSERT DROP 2DROP
CART @ OLD-CART @ = ASSERT CART# @ 32768 = ASSERT MAPPER @ {kind} = ASSERT''')
    help_text = run(['play.fs', '--help'])
    assert 'ascii8/konami 2 MiB' in help_text and 'ascii16 4 MiB' in help_text
    # A valid CRC does not make an unreachable ASCII8/Konami bank valid state.
    state = bytearray((out/'large-ascii8-1-base.mss').read_bytes())
    # Base blocks before BANKS: RAM, VRAM, picture, VREG, two sprite lines,
    # input/joy lines, expanded flags, subslots, device table.
    nvars = struct.unpack_from('<I', state, 24)[0]
    bank_offset = 64+nvars*8+65536+16384+49152+8+256+256+16+2+4+4+16
    struct.pack_into('<q', state, bank_offset, 256)
    struct.pack_into('<I', state, 32, zlib.crc32(state[64:]))
    struct.pack_into('<I', state, 36, zlib.crc32(state[:36]))
    (out/'large-invalid-bank.mss').write_bytes(state)
    msx2_forth('large-bank-reject', 1, r'''1 MAPPER ! S" build/fixtures/banks-2097152.rom" LOAD-CART MSX-RESET RUN-FRAME
S" build/validation/large-bank-before.mss" MSX-SAVE
S" build/validation/large-invalid-bank.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/large-bank-after.mss" MSX-SAVE''')
    assert (out/'large-bank-before.mss').read_bytes() == (out/'large-bank-after.mss').read_bytes()
