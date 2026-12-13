"""Independent V9958 RGB/scroll model from Yamaha (1988), printed pp. 5-10.

YJK rounding and palette DAC mapping follow Grauw's YJK article; see PLAN.md.
The existing independent character/sprite references supply unscrolled pixels.
"""
import random
import struct
from state_formats import sigmsx02, rgb_start
import zlib


DEFAULT = [0x000, 0x000, 0x611, 0x733, 0x117, 0x327, 0x151, 0x627,
           0x171, 0x373, 0x661, 0x664, 0x411, 0x265, 0x555, 0x777]
RGB_BYTES = 434176


def palette():
    def level(v): return ((v << 2) | (v >> 1))*255//31
    return [(level((v >> 4) & 7) << 16) | (level(v >> 8) << 8) | level(v & 7) for v in DEFAULT]


def grb(v):
    return (((v >> 2) & 7)*255//7 << 16) | ((v >> 5)*255//7 << 8) | ([0, 2, 4, 7][v & 3]*255//7)


def yjk(y, j, k):
    values = [y+j, y+k, (5*y-2*j-k+2)//4]
    r, g, b = [max(0, min(31, v))*255//31 for v in values]
    return (r << 16) | (g << 8) | b


def video_tests(root, out, msx2_forth, picture, sprites):
    rng = random.Random(9958)
    vram = bytearray(rng.randbytes(131072))
    # Two on-screen sprites; remaining slots are terminated. Distinct palette colors.
    vram[0x1fe00:0x1fe0c] = bytes([255, 4, 0, 0, 255, 48, 1, 0, 216, 0, 0, 0])
    vram[0x1fc00:0x1fc10] = bytes([6]*16)
    vram[0x1fc10:0x1fc20] = bytes([11]*16)
    vram[0x1f800:0x1f810] = bytes([255]*16)
    (out/'v9958-vram.bin').write_bytes(vram)
    pal = palette()
    cases = []
    for mode in [0, 2, 4, 8, 12, 16, 20, 28]:
        for two in [0, 1]:
            for fine in range(8):
                cases.append(dict(mode=mode, control=two | (2 if fine & 1 else 0),
                                  coarse=[0, 1, 31, 32, 33, 63, 17, 2][fine], fine=fine))
        for coarse in [0, 1, 31, 32, 33, 63]:
            cases.append(dict(mode=mode, control=3, coarse=coarse, fine=0))
    for mode in [20, 28]:
        for attribute in [0, 16]:
            for two in [0, 1]:
                for fine in range(8):
                    cases.append(dict(mode=mode, control=8 | attribute | two | (2 if fine & 1 else 0),
                                      coarse=[0, 1, 31, 32, 33, 63, 17, 2][fine], fine=fine))
    cases += [dict(mode=28, control=c, coarse=1, fine=7, sprite=True) for c in [8, 24, 27]]
    cases += [dict(mode=12, control=3, coarse=33, fine=7, sprite=True)]
    cases += [dict(mode=28, control=c, coarse=63, fine=7, off=True) for c in [8, 24]]
    cases += [dict(mode=m, control=3, coarse=31, fine=7) for m in [1, 9]]
    body = r''': VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
S" build/validation/v9958-vram.bin" R/O BIN OPEN-FILE THROW >R
VRAM 131072 R@ READ-FILE THROW 131072 = ASSERT R> CLOSE-FILE THROW
VARIABLE OUTPUT
S" build/validation/v9958-lines.bin" W/O BIN CREATE-FILE THROW OUTPUT !
'''
    expected = []
    cache = {}
    def cached_picture(regs):
        key = tuple(regs[:25])
        if key not in cache:
            cache[key] = picture(vram, regs, {'s0': 0, 'hit': 0, 'x': 0, 'y': 0})
        return cache[key]
    rows = [0, 6, 191, 211]
    for number, c in enumerate(cases):
        regs = [0]*64
        regs[0] = (c['mode'] & 28)//2
        regs[1] = 64 | (16 if c['mode'] & 1 else 8 if c['mode'] & 2 else 0)
        if c.get('off'): regs[1] &= ~64
        regs[2] = 0x7f
        regs[3] = 0xff; regs[4] = 0x3f; regs[5] = 0xff; regs[6] = 0x3f
        regs[7] = 0xb6; regs[8] = 8 | (0 if c.get('sprite') else 2)
        regs[9] = 128; regs[10] = 3; regs[11] = 3; regs[23] = 37
        if c.get('sprite'): regs[23] = 0
        regs[25] = c['control']; regs[26] = c['coarse']; regs[27] = c['fine']
        body += '\n'.join(f'{v} VREG {i} + C!' for i, v in enumerate(regs)) + '\nPAL-ALL\n'
        mode, control = c['mode'], c['control']
        is_yjk = mode in [20, 28] and control & 8
        # Build unscrolled page images without sprites. This model's page construction
        # is independent of the emulator's line/cell transfer functions.
        base = list(regs); base[8] |= 2
        if control & 1 and mode not in [1, 9]:
            base[2] &= ~32; p0 = cached_picture(base)
            base[2] |= 32; p1 = cached_picture(base)
        else:
            p0 = cached_picture(base); p1 = p0
        for row in rows:
            body += f'{row} V3-LINE RGB-PICTURE {row*2048} + 2048 OUTPUT @ WRITE-FILE THROW\n'
            def backdrop(x):
                if is_yjk: return pal[regs[7] & 15]
                if mode == 28: return grb(regs[7])
                if mode == 16: return pal[((regs[7] & 3) if x & 1 else (regs[7] >> 2) & 3)]
                return pal[regs[7] & 15]
            if is_yjk:
                colors = []
                for page in ([0, 65536] if control & 1 else [65536]):
                    for sx in range(256):
                        a = page + ((row+regs[23]) & 255)*256 + (sx//4)*4
                        q = vram[a:a+4]
                        k, j = (q[0] & 7) + 8*(q[1] & 7), (q[2] & 7) + 8*(q[3] & 7)
                        if j >= 32: j -= 64
                        if k >= 32: k -= 64
                        v = q[sx % 4]
                        color = pal[v >> 4] if control & 16 and v & 8 else yjk(v >> 3, j, k)
                        colors += [color, color]
            else:
                indexes = list(p0[row*512:(row+1)*512]) + (list(p1[row*512:(row+1)*512]) if control & 1 and mode not in [1, 9] else [])
                colors = [grb(v) if mode == 28 else pal[v] for v in indexes]
            if not regs[1] & 64: line = [backdrop(x) for x in range(512)]
            elif mode in [1, 9]: line = colors[:512]
            else:
                shift = 2*regs[27]
                # Coarse is a page-relative left offset; fine creates a right shift.
                origin = (regs[26] & (63 if control & 1 else 31))*16
                line = [backdrop(x) if x < shift else colors[(x-shift+origin) % len(colors)] for x in range(512)]
            if c.get('sprite') and regs[1] & 64:
                overlay = [None]*512
                sprites(lambda a: vram[a & 131071], regs, (row+regs[23]) & 255,
                        8 if is_yjk else mode, overlay, {'s0': 0, 'hit': 0, 'x': 0, 'y': 0})
                for x, value in enumerate(overlay):
                    if value is not None: line[x] = grb(value) if mode == 28 and not is_yjk else pal[value]
            if control & 2 and mode not in [1, 9]: line[:16] = [backdrop(x) for x in range(16)]
            expected.append((number, row, struct.pack('<512I', *line)))
    body += 'OUTPUT @ CLOSE-FILE THROW\n'
    msx2_forth('v9958-video', 2, body)
    actual = (out/'v9958-lines.bin').read_bytes()
    assert len(actual) == len(expected)*2048
    for i, (case, row, want) in enumerate(expected):
        got = actual[i*2048:(i+1)*2048]
        if got != want:
            byte = next(x for x, pair in enumerate(zip(got, want)) if pair[0] != pair[1])
            raise AssertionError(f'V9958 case {case} {cases[case]} row {row} pixel {byte//4}: {got[byte]} != {want[byte]}')
    msx2_forth('v9958-table', 2, r'''S" build/validation/yjk-table.bin" W/O BIN CREATE-FILE THROW >R
YJK-TABLE 524288 R@ WRITE-FILE THROW R> CLOSE-FILE THROW''')
    table = struct.pack('<131072I', *(yjk(y, j if j < 32 else j-64, k if k < 32 else k-64)
                                   for j in range(64) for k in range(64) for y in range(32)))
    assert (out/'yjk-table.bin').read_bytes() == table
    print(f'  V9958: {len(cases)} display cases / {len(expected)} RGB lines / 131072 YJK colors', flush=True)


def port_tests(root, out, msx2_forth):
    # CMD=1 in character modes uses G7 byte coordinates. Bitmap coordinates stay native.
    for machine in [1, 2]:
        body = r''': VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
'''
        for mode in [0, 1, 2, 4, 8, 9, 12, 16, 20, 28]:
            for enable in [0, 64]:
                bpp = 2 if mode in [12, 20] else 4 if mode == 16 else 1 if mode == 28 or machine == 2 and enable else 0
                body += 'MSX-RESET VRAM 131072 ERASE\n'
                body += f'{(mode & 28)//2} 0 VW! {64 | (16 if mode & 1 else 8 if mode & 2 else 0)} 1 VW! {enable} 25 VW!\n'
                body += f'DOTS/BYTE {bpp} = ASSERT\n'
                body += '3 36 VW! 2 38 VW! 2 40 VW! 1 42 VW! 123 44 VW! 192 46 VW!\n'
                if bpp:
                    address = 2*(128 if mode in [12, 16] else 256) + 3//bpp
                    body += f'VRAM {address} + C@ 123 = ASSERT\n'
                else: body += 'CMD @ 0= ASSERT VRAM 515 + C@ 0= ASSERT\n'
        if machine == 2:
            body += r'''MSX-RESET
0 124 MSX2-PORT! ASSERT 255 125 MSX2-PORT! ASSERT
124 PORT-READ 255 = ASSERT 125 PORT-READ 255 = ASSERT
DEVICES 13 + C@ 6 = ASSERT
15 SLOT-A ! 4 SUBSLOTS 3 + C! REMAP
16384 READ MUSICROM C@ = ASSERT 32767 READ MUSICROM 16383 + C@ = ASSERT
1 15 VW! V2-STATUS@ 62 AND 4 = ASSERT
\ Standard MSX2+ does not connect the V9958 WAIT output (Datapack 8.2.2).
CREATE WTE-CODE 62 C, 85 C, 211 C, 152 C, 219 C, 152 C, 219 C, 153 C,
211 C, 154 C, 211 C, 155 C, 118 C,
: WTE-CYCLES { wte -- ticks }
 MSX-RESET RAM 65536 ERASE RAM 0 256 MAP-RAM WTE-CODE RAM 13 MOVE
 wte 25 VW! 6 0 VW! 64 1 VW!
 BEGIN HALTED @ 0= WHILE CYCLES @ 1+ RUN REPEAT
 25 VR@ wte = ASSERT CYCLES @ ;
0 WTE-CYCLES 73 = ASSERT 4 WTE-CYCLES 73 = ASSERT
'''
        msx2_forth(f'v9958-ports-{machine}', machine, body)


def state_tests(root, out, msx2_forth):
    setup = r''': VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
: FINISH-IMAGE 6 0 VW! 0 25 VW! 212 100 DO I V3-LINE LOOP ;
'''
    msx2_forth('v9958-state', 2, setup + r'''RUN-FRAME
14 0 VW! 64 1 VW!
S" build/validation/v9958-vram.bin" R/O BIN OPEN-FILE THROW >R
VRAM 131072 R@ READ-FILE THROW DROP R> CLOSE-FILE THROW
63 2 VW! 130 8 VW! 128 9 VW! 27 25 VW! 33 26 VW! 7 27 VW!
: FIRST-HALF 100 0 DO I V3-LINE LOOP ; FIRST-HALF
\ A palette change must not recolor RGB lines already rendered in this frame.
6 16 VW! 0 V2-PALETTE! 0 V2-PALETTE!
S" build/validation/v9958-mid.mss" MSX-SAVE
FINISH-IMAGE S" build/validation/v9958-direct.mss" MSX-SAVE
S" build/validation/v9958-mid.mss" MSX-LOAD
25 VR@ 27 = ASSERT 26 VR@ 33 = ASSERT 27 VR@ 7 = ASSERT
FINISH-IMAGE S" build/validation/v9958-restored.mss" MSX-SAVE
''')
    msx2_forth('v9958-state-process', 2, setup + r'''
S" build/validation/v9958-mid.mss" MSX-LOAD FINISH-IMAGE
S" build/validation/v9958-process.mss" MSX-SAVE
''')
    direct = (out/'v9958-direct.mss').read_bytes()
    assert direct == (out/'v9958-restored.mss').read_bytes() == (out/'v9958-process.mss').read_bytes()
    # Stage 4 has neither the four PAL timing variables nor the RGB block. A
    # indexed screen can reconstruct it using the saved palette and SHOW-G7.
    msx2_forth('v9958-legacy-source', 2, r''': FRAMES 50 0 DO RUN-FRAME LOOP ; FRAMES
RGB-RESTORE S" build/validation/v9958-legacy-source.mss" MSX-SAVE''')
    current = sigmsx02((out/'v9958-legacy-source.mss').read_bytes())
    variables = struct.unpack_from('<I', current, 24)[0]
    end_variables = 64 + variables * 8
    old = current[:end_variables-32] + current[end_variables:-RGB_BYTES]
    struct.pack_into('<I', old, 24, variables-4)
    struct.pack_into('<I', old, 8, len(old))
    struct.pack_into('<I', old, 28, struct.unpack_from('<I', old, 28)[0]-1)
    struct.pack_into('<I', old, 32, zlib.crc32(old[64:]))
    struct.pack_into('<I', old, 36, zlib.crc32(old[:36]))
    (out/'v9958-stage4.mss').write_bytes(old)
    msx2_forth('v9958-stage4-load', 2, r'''
S" build/validation/v9958-stage4.mss" MSX-LOAD
S" build/validation/v9958-upgraded.mss" MSX-SAVE''')
    assert current == sigmsx02((out/'v9958-upgraded.mss').read_bytes())
    invalid = bytearray(direct); invalid[rgb_start(direct)+3] = 1
    struct.pack_into('<I', invalid, 32, zlib.crc32(invalid[64:]))
    struct.pack_into('<I', invalid, 36, zlib.crc32(invalid[:36]))
    (out/'v9958-invalid-rgb.mss').write_bytes(invalid)
    msx2_forth('v9958-invalid-rgb', 2, r'''
S" build/validation/v9958-direct.mss" MSX-LOAD
S" build/validation/v9958-rgb-before.mss" MSX-SAVE
S" build/validation/v9958-invalid-rgb.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/v9958-rgb-after.mss" MSX-SAVE
''')
    assert (out/'v9958-rgb-before.mss').read_bytes() == (out/'v9958-rgb-after.mss').read_bytes()
