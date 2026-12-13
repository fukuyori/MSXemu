"""V9938 command reference from the Yamaha/ASCII data book, pp. 54-85.

The reference addresses a flat bit stream and applies boolean truth tables.
It neither calls nor imports the emulator's command/pixel routines.
EQ follows the MSX2 Technical Handbook (the English data book reverses it).
Unspecified edge/tie behavior is recorded in docs/PLAN.md.
"""
import random
import struct
import zlib


OPS = (0, 1, 2, 3, 4, 8, 9, 10, 11, 12)


def command_tests(root, out, msx2_forth):
    rng = random.Random(9938)
    seed = rng.randbytes(131072)
    (out / 'command-seed.bin').write_bytes(seed)
    total = 0
    for mode, width, bits in [(12, 256, 4), (16, 512, 2), (20, 512, 4), (28, 256, 8)]:
        ppb = 8 // bits
        mask = (1 << bits) - 1
        cases = []
        # Each operation, including transparent source zero, at an unaligned X.
        for op in OPS:
            for color in [0, 0xe5]:
                for cmd in [5, 8, 9, 11, 7]:
                    cases.append(dict(cmd=cmd, op=op, color=color))
        # All directions, overlap in both axes and clipping at both X boundaries.
        for direction in [0, 4, 8, 12]:
            for cmd in [8, 9, 10, 11, 12, 13, 14, 15]:
                cases.append(dict(cmd=cmd, arg=direction, sx=30, sy=4, dx=31, dy=5))
                cases.append(dict(cmd=cmd, arg=direction, sx=width-3, dx=width-2, nx=13))
                cases.append(dict(cmd=cmd, arg=direction, sx=2, dx=1, nx=13))
        for cmd in [8, 9, 10, 11, 12, 13, 14, 15]:
            cases.append(dict(cmd=cmd, dx=width-5, sx=width-7, nx=0, ny=2))
            cases.append(dict(cmd=cmd, dx=0, sx=0, nx=ppb, ny=0))
            cases.append(dict(cmd=cmd, dy=1023, sy=1023, ny=3))
            cases.append(dict(cmd=cmd, dy=0, sy=0, ny=3, arg=8))
        if ppb > 1:
            for cmd in [12, 13, 15]:
                cases.append(dict(cmd=cmd, nx=1, dx=0, sx=0, ny=1))
        for arg in range(16):
            if arg & 2: continue
            for major, minor in [(0, 0), (1, 0), (4, 2), (9, 3), (8, 8), (1023, 0)]:
                cases.append(dict(cmd=7, arg=arg, nx=major, ny=minor, dx=10, dy=10))
            cases.append(dict(cmd=7, arg=arg, nx=13, ny=7, dx=1 if arg & 4 else width-2))
        for x in range(ppb):
            cases.append(dict(cmd=4, sx=x))
            cases.append(dict(cmd=5, dx=x, color=255))
        for arg in [0, 2, 4, 6]:
            for color in [0, mask]:
                cases.append(dict(cmd=6, arg=arg, color=color, sx=width//2))
        # Explicit search found/not-found, X8 and equality/inequality.
        for arg in [0, 2, 4, 6]:
            cases.append(dict(cmd=6, arg=arg, color=mask, sx=width-4,
                              search=True))
            cases.append(dict(cmd=6, arg=arg, color=mask, sx=width-4,
                              search='miss'))

        body = r'''VARIABLE CASE#
: ASSERT 1 CHECK# +! 0= IF ." FAIL case " CASE# @ . ." check " CHECK# @ . CR -1 THROW THEN ;
: VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
CREATE ORIGINAL 131072 ALLOT
S" build/validation/command-seed.bin" R/O BIN OPEN-FILE THROW >R
ORIGINAL 131072 R@ READ-FILE THROW 131072 = ASSERT R> CLOSE-FILE THROW
VARIABLE OUTPUT
'''
        body += f'S" build/validation/commands-{mode}.bin" W/O BIN CREATE-FILE THROW OUTPUT !\n'
        body += r''': DUMP-RESULT
 VRAM 131072 OUTPUT @ WRITE-FILE THROW
 VREG 32 + 15 OUTPUT @ WRITE-FILE THROW
 V2-S7 8 OUTPUT @ WRITE-FILE THROW
 V2-BD 8 OUTPUT @ WRITE-FILE THROW
 V2-BX 8 OUTPUT @ WRITE-FILE THROW ;
: FINISH-CMD
 CMD @ IF 2 15 VW! V2-STATUS@ 1 AND 1 = ASSERT
 CMD-END @ 1- CYCLES ! V2-STATUS@ 1 AND 1 = ASSERT
 CMD-END @ CYCLES ! V2-STATUS@ 1 AND 0= ASSERT THEN ;
'''
        expected = []
        for index, options in enumerate(cases):
            body += f'{index} CASE# !\n'
            p = dict(cmd=8, op=0, sx=13, sy=3, dx=17, dy=8, nx=7, ny=3, color=0xa5, arg=0)
            p.update(options)
            cmd, op, arg = p['cmd'], p['op'], p['arg']
            sx, sy, dx, dy = (p[k] for k in ['sx', 'sy', 'dx', 'dy'])
            nx, ny = p['nx'], p['ny']
            tx, ty = (-1 if arg & 4 else 1), (-1 if arg & 8 else 1)
            vram = bytearray(seed)
            regs = bytearray(struct.pack('<6H3B', sx, sy, dx, dy, nx, ny, p['color'], arg, op))
            s7 = bd = bx = 0

            def location(x, y):
                bit = ((y % 1024) * width + x) * bits
                return (bit // 8) % len(vram), 8 - bits - bit % 8

            def get(x, y):
                address, shift = location(x, y)
                return (vram[address] >> shift) & mask

            def put(x, y, src):
                src &= mask
                dst = get(x, y)
                if op & 8 and src == 0: return
                result = 0
                for b in range(bits):
                    sc, dc = (src >> b) & 1, (dst >> b) & 1
                    value = [sc, sc and dc, sc or dc, sc != dc, 1-sc][op & 7]
                    result += int(value) * (2 ** b)
                address, shift = location(x, y)
                # Replace a substring of an eight-bit representation (not an emulator word).
                data = list(f'{vram[address]:08b}')
                start = 8 - bits - shift
                data[start:start+bits] = f'{result:0{bits}b}'
                vram[address] = int(''.join(data), 2)

            if p.get('search'):
                fill = 255 if p['search'] == 'miss' and arg & 2 else 0
                vram[:] = bytes([fill])*len(vram)
                # A match is two dots away, including X8 in 512-wide modes.
                body += f'MSX-RESET {mode//2} 0 VW! 64 1 VW! VRAM 131072 {fill} FILL\n'
                if p['search'] != 'miss':
                    put(sx + 2*tx, sy, mask)
                    address, shift = location(sx + 2*tx, sy)
                    body += f'{vram[address]} VRAM {address} + C!\n'
            else:
                # Seed bytes describe the selected mode's logical address view.
                body += f'MSX-RESET {mode//2} 0 VW! 64 1 VW! ORIGINAL VRAM 131072 MOVE\n'
            body += ' '.join(f'{v} {32+i} VW!' for i, v in enumerate(regs)) + '\n'
            body += f'{cmd*16+op} 46 VW!\n'

            if cmd in [4, 5]:
                if cmd == 4:
                    s7 = get(sx, sy); regs[12] = s7
                else: put(dx, dy, p['color'])
            elif cmd == 6:
                x = sx
                while 0 <= x < width:
                    if (get(x, sy) == (p['color'] & mask)) != bool(arg & 2):
                        bd = 1; break
                    x += tx
                bx = x & 511
            elif cmd == 7:
                # Closed-form nearest lattice positions, independent of the incremental
                # Bresenham implementation. Exact half-way ties advance the minor axis.
                y = last_y = dy
                for step in range(nx+1):
                    offset = ((step*ny + nx//2) // nx) if nx else 0
                    x = dx + tx*(offset if arg & 1 else step)
                    y = dy + ty*(step if arg & 1 else offset)
                    if not 0 <= x < width:
                        if not arg & 1: y = last_y
                        break
                    if y < 0: break
                    put(x, y, p['color'])
                    last_y = y
                    if arg & 1: y += ty
                struct.pack_into('<H', regs, 6, y & 65535)
            else:
                high = cmd >= 12
                unit = ppb if high else 1
                if high:
                    sx = sx//ppb*ppb; dx = dx//ppb*ppb
                    count = (nx//ppb or 512//ppb)
                else: count = nx or 512
                if cmd == 14: count = width//ppb
                starts = [sx] if cmd == 10 else [dx]
                if cmd in [9, 13]: starts.append(sx)
                count = min([count] + [(x//unit+1 if tx < 0 else (width-x)//unit) for x in starts])
                requested_rows = ny or 1024
                rows = requested_rows
                if ty < 0:
                    if cmd in (9, 10, 13, 14): rows = min(rows, sy+1)
                    if cmd != 10: rows = min(rows, dy+1)
                transfers = []
                read_colors = []
                for row in range(rows):
                    for col in range(count):
                        xx, yy = dx + tx*col*unit, (dy+ty*row) % 1024
                        rx, ry = sx + tx*col*unit, (sy+ty*row) % 1024
                        if cmd == 10: read_colors.append(get(rx, ry)); continue
                        if cmd in [11, 15]:
                            color = p['color'] if not transfers else rng.randrange(256)
                            transfers.append(color)
                        elif cmd in [9, 13, 14]:
                            if cmd == 14: rx = xx
                            color = vram[location(rx, ry)[0]] if high else get(rx, ry)
                        else: color = p['color']
                        if high: vram[location(xx, yy)[0]] = color
                        else: put(xx, yy, color)
                if cmd in [11, 15]:
                    body += '2 15 VW!\n'
                    for color in transfers[1:]:
                        body += f'V2-STATUS@ 129 AND 129 = ASSERT {color} 44 VW!\n'
                    body += 'V2-STATUS@ 129 AND 128 = ASSERT\n'
                    regs[12] = transfers[-1]
                if cmd == 10:
                    # LMCM finishes when its last dot is buffered, before the CPU reads it.
                    for n, color in enumerate(read_colors):
                        body += f'2 15 VW! V2-STATUS@ 129 AND {128 if n == len(read_colors)-1 else 129} = ASSERT '
                        body += f'7 15 VW! V2-STATUS@ {color} = ASSERT\n'
                    body += '2 15 VW! V2-STATUS@ 129 AND 0= ASSERT\n'
                    s7 = read_colors[-1]; regs[12] = s7
                if cmd in [9, 10, 13, 14]: struct.pack_into('<H', regs, 2, (sy+ty*rows) & 65535)
                if cmd != 10: struct.pack_into('<H', regs, 6, (dy+ty*rows) & 65535)
                struct.pack_into('<H', regs, 10, requested_rows-rows)
            body += 'FINISH-CMD\n'
            if cmd == 6:
                body += f'2 15 VW! V2-STATUS@ 16 AND {bd*16} = ASSERT\n'
                body += f'8 15 VW! V2-STATUS@ {bx & 255} = ASSERT\n'
                body += f'9 15 VW! V2-STATUS@ {254 | (bx >> 8)} = ASSERT\n'
            if cmd == 4:
                body += f'7 15 VW! V2-STATUS@ {s7} = ASSERT V2-STATUS@ {s7} = ASSERT\n'
            body += 'DUMP-RESULT DEPTH 0= ASSERT\n'
            expected.append((p, bytes(vram) + regs + struct.pack('<3q', s7, bd, bx)))
        body += 'OUTPUT @ CLOSE-FILE THROW\n'
        msx2_forth(f'commands-{mode}', 1, body.replace('ASSERT', 'COMMAND-ASSERT'))
        actual = (out/f'commands-{mode}.bin').read_bytes()
        size = 131072 + 15 + 24
        assert len(actual) == size*len(cases)
        for index, (p, want) in enumerate(expected):
            got = actual[index*size:(index+1)*size]
            if got != want:
                first = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
                raise AssertionError(f'mode={mode}, case={index}, {p}, byte={first}: {got[first]} != {want[first]}')
        total += len(cases)
    print(f'  V9938 commands: {total} whole-VRAM / register comparisons', flush=True)


def state_tests(root, out, msx2_forth):
    setup = r''': VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
: SETUP-CMD
 MSX-RESET RUN-FRAME VREG 32 + 15 ERASE VRAM 131072 ERASE
 6 0 VW! 64 1 VW! 1 36 VW! 2 38 VW! 7 40 VW! 2 42 VW! 5 44 VW! ;
: END-WRITE 13 0 DO I 44 VW! LOOP ;
: END-READ 7 15 VW! 13 0 DO V2-STATUS@ DROP LOOP ;
'''
    for cmd, finish in [(11, 'END-WRITE'), (15, 'END-WRITE'), (10, 'END-READ')]:
        # HMMC has three bytes per row (NX low bit ignored), hence five later writes.
        end = '5 0 DO I 44 VW! LOOP' if cmd == 15 else finish
        if cmd == 10: start = 'SETUP-CMD 1 32 VW! 2 34 VW! 160 46 VW!'
        else: start = f'SETUP-CMD {cmd*16+8} 46 VW!'
        msx2_forth(f'command-state-{cmd}', 1, setup + start + f'''
S" build/validation/cmd-{cmd}-base.mss" MSX-SAVE
: END-CMD {end} ; END-CMD
S" build/validation/cmd-{cmd}-direct.mss" MSX-SAVE
S" build/validation/cmd-{cmd}-base.mss" MSX-LOAD END-CMD
S" build/validation/cmd-{cmd}-restored.mss" MSX-SAVE
''')
        msx2_forth(f'command-state-new-process-{cmd}', 1, setup + f'''
S" build/validation/cmd-{cmd}-base.mss" MSX-LOAD
: END-CMD {end} ; END-CMD
S" build/validation/cmd-{cmd}-new-process.mss" MSX-SAVE
''')
        assert (out/f'cmd-{cmd}-direct.mss').read_bytes() == (out/f'cmd-{cmd}-restored.mss').read_bytes()
        assert (out/f'cmd-{cmd}-direct.mss').read_bytes() == (out/f'cmd-{cmd}-new-process.mss').read_bytes()
    msx2_forth('command-stop', 1, setup + r'''
SETUP-CMD 176 46 VW! CMD @ 11 = ASSERT
100000 CYCLES ! CMD-UPDATE CMD @ 11 = ASSERT 0 CYCLES !
3 46 VW! CMD @ 0= ASSERT CMD-TR @ 1 = ASSERT 46 VR@ 3 = ASSERT
VRAM 2 128 * + C@ 5 = ASSERT
99 44 VW! VRAM 2 128 * + C@ 5 = ASSERT
0 0 VW! 192 46 VW! CMD @ 0= ASSERT
SETUP-CMD 192 46 VW! 2 15 VW! V2-STATUS@ 1 AND 1 = ASSERT
0 46 VW! V2-STATUS@ 129 AND 0= ASSERT
''')
    msx2_forth('command-search-state', 1, setup + r'''
SETUP-CMD 1 V2-BD ! 300 V2-BX !
S" build/validation/search-state.mss" MSX-SAVE
0 V2-BD ! 0 V2-BX ! S" build/validation/search-state.mss" MSX-LOAD
V2-BD @ 1 = ASSERT V2-BX @ 300 = ASSERT
''')
    current = bytearray((out/'search-state.mss').read_bytes())
    variables = struct.unpack_from('<I', current, 24)[0]
    position = 64 + (variables-6)*8

    def checksums(b):
        struct.pack_into('<I', b, 32, zlib.crc32(b[64:]))
        struct.pack_into('<I', b, 36, zlib.crc32(b[:36]))
        return b

    # Stage 3 lacks BD/BX, the PAL timing cells, and the Stage 5 RGB block.
    legacy = current[:position] + current[position+48:-434176]
    struct.pack_into('<I', legacy, 8, len(legacy))
    struct.pack_into('<I', legacy, 24, variables-6)
    struct.pack_into('<I', legacy, 28, struct.unpack_from('<I', current, 28)[0]-1)
    (out/'command-legacy.mss').write_bytes(checksums(legacy))
    msx2_forth('command-legacy-load', 1, setup + r'''
S" build/validation/command-legacy.mss" MSX-LOAD
V2-BD @ 0= ASSERT V2-BX @ 0= ASSERT
S" build/validation/command-legacy-expanded.mss" MSX-SAVE
''')
    reset = bytearray(current); reset[position:position+16] = bytes(16)
    assert (out/'command-legacy-expanded.mss').read_bytes() == checksums(reset)
    # Correct CRCs do not make invalid BD/BX acceptable. Legacy checksums are
    # checked before migration, and failure must leave the running state intact.
    bad = []
    for name, offset, value in [('bd', position, 2), ('bx', position+8, 512)]:
        b = bytearray(current); struct.pack_into('<q', b, offset, value)
        path = f'command-invalid-{name}.mss'; (out/path).write_bytes(checksums(b)); bad.append(path)
    for name, offset in [('payload', 70), ('header', 12)]:
        b = bytearray(legacy); b[offset] ^= 1
        path = f'command-invalid-old-{name}.mss'; (out/path).write_bytes(b); bad.append(path)
    body = setup + 'SETUP-CMD S" build/validation/command-reject-before.mss" MSX-SAVE\n'
    for path in bad:
        body += f'S" build/validation/{path}" \' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP\n'
    body += 'S" build/validation/command-reject-after.mss" MSX-SAVE\n'
    msx2_forth('command-state-reject', 1, body)
    assert (out/'command-reject-before.mss').read_bytes() == (out/'command-reject-after.mss').read_bytes()
