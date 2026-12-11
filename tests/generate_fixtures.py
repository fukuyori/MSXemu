"""Generate MIT-licensed diagnostic cartridges. No third-party game data."""
from pathlib import Path

def demo():
    p=bytearray(b'AB\x10\x40'+bytes(12)); c=bytearray()
    def emit(*b): c.extend(b)
    def out(v,port): emit(0x3e,v,0xd3,port)
    def reg(r,v): out(v,0x99);out(0x80|r,0x99)
    emit(0xf3,0x31,0,0xf0)
    for i,v in enumerate([0,0x60,6,0x80,0,0x36,7,0xf1]):reg(i,v)
    out(0,0x99);out(0x40,0x99);emit(0x01,0,8,0x16,0)
    emit(0x7a,0xd3,0x98,0xee,0xff,0x57,0x0b,0x78,0xb1,0x20,0xf5)
    out(0,0x99);out(0x60,0x99);emit(0x06,32,0x3e,0xf4,0xd3,0x98,0x10,0xfc)
    out(0,0x99);out(0x58,0x99);emit(0x01,0,3,0x3e,1)
    emit(0xd3,0x98,0x0b,0x57,0x78,0xb1,0x7a,0x20,0xf7)
    out(0,0x99);out(0x5b,0x99);out(208,0x98)
    for r,v in [(0,254),(1,0),(7,0xbe),(8,10),(15,0x8f)]:out(r,0xa0);out(v,0xa1)
    emit(0xfb,0x76)
    loop=0x4000+len(p)+len(c)
    out(8,0xaa);emit(0xdb,0xa9,0xe6,15,0xf6,0x10,0xd3,0x99);out(0x87,0x99)
    emit(0x21,0,0xc0,0x34,0x76,0xc3,loop&255,loop>>8)
    p.extend(c);p.extend(bytes(32768-len(p)));return bytes(p)


def msx2_demo(plus=False):
    """212-line G6 or scrolling YJK/YAE, sprites and three AY voices; Z80 runtime."""
    p = bytearray(b'AB\x10\x40'+bytes(12)); code = bytearray()
    def emit(*b): code.extend(b)
    def out(value, port): emit(0x3e, value, 0xd3, port)
    def reg(r, value): out(value, 0x99); out(0x80 | r, 0x99)
    emit(0xf3, 0x31, 0x00, 0xf0)
    for r, v in [(0, 14 if plus else 10), (1, 0x60), (2, 0x3f), (5, 0xff),
                 (6, 0x3f), (7, 5), (8, 8), (9, 128), (11, 3), (14, 0),
                 (23, 0), (25, 27 if plus else 0), (26, 0), (27, 0)]: reg(r, v)
    # Two full 64 KiB writes: the bitmap address counter carries through R#14.
    out(0, 0x99); out(0x40, 0x99)
    for _ in range(2):
        emit(0x01, 0, 0, 0x16, 0)  # BC=0 means 65536 iterations, D=pattern
        emit(0x7a, 0xd3, 0x98, 0x14, 0x0b, 0x78, 0xb1, 0x20, 0xf7)
    for r, v in [(0, 180), (1, 0), (2, 127), (3, 0), (4, 96), (5, 0),
                 (6, 31), (7, 0x80), (8, 10), (9, 8), (10, 6)]:
        out(r, 0xa0); out(v, 0xa1)
    emit(0xaf, 0x32, 0, 0xc0, 0x32, 1, 0xc0, 0xfb)
    loop = 0x4000+len(p)+len(code)
    emit(0x76, 0x3a, 0, 0xc0, 0x3c, 0x32, 0, 0xc0)
    if plus:
        emit(0x20, 4, 0x21, 1, 0xc0, 0x34)  # count the ninth scroll bit on wrap
        # Coarse left shift and fine right shift form a one-dot left scroll.
        emit(0x0f, 0x0f, 0x0f, 0xe6, 31, 0x47, 0x3a, 1, 0xc0, 0xe6, 1,
             0x07, 0x07, 0x07, 0x07, 0x07, 0xb0, 0xd3, 0x99); out(0x9a, 0x99)
        emit(0x3a, 0, 0xc0, 0xe6, 7, 0xee, 7, 0xd3, 0x99); out(0x9b, 0x99)
    emit(0xc3, loop & 255, loop >> 8)
    p.extend(code); p.extend(bytes(32768-len(p))); return bytes(p)

def generate(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    (directory/'demo.rom').write_bytes(demo())
    (directory/'msx2-demo.rom').write_bytes(msx2_demo())
    (directory/'msx2plus-demo.rom').write_bytes(msx2_demo(plus=True))
    for size in [8192,16384,32768,65536,131072,262144,524288,1048576,2097152,4194304]:
        # Low byte retains the old per-bank pattern; byte 1 distinguishes bank 256+
        # from the same low byte in the first half of a 4 MiB ASCII16 ROM.
        (directory/f'banks-{size}.rom').write_bytes(b''.join(
            bytes([i & 255, i >> 8]) + bytes([i & 255])*8190 for i in range(size//8192)))

if __name__=='__main__':
    import sys
    generate(sys.argv[1] if len(sys.argv)>1 else 'build/fixtures')
