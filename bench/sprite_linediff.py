"""Line-by-line differential check of sprite mode 2 on random register/VRAM inputs.
MIT 2026 fukuyori

usage, from the repository root: sprite_linediff.py CASES SEED ROOT-A ROOT-B"""
import random, subprocess, sys, tempfile, pathlib
N, seed = int(sys.argv[1]), int(sys.argv[2])
rnd = random.Random(seed); here = pathlib.Path('build').resolve()
tmp = pathlib.Path(tempfile.mkdtemp(dir=here, prefix='ld-'))
MODES = [8, 12, 16, 20, 28]; cases = []; blob = bytearray()
for n in range(N):
    machine = rnd.choice((1, 2)); mode = MODES[n % 5]
    v = bytearray(rnd.randbytes(131072))
    r5, r11 = rnd.randrange(256) | 3, rnd.randrange(4) if n % 3 else 0
    if n % 7 == 0: r5, r11 = 3, 0           # attribute table at 0: colour table wraps to 1FE00h
    attr = (r11 & 3) << 15 | (r5 & 252) << 7
    centre = rnd.randrange(256); spread = rnd.choice((4, 12, 40, 255))
    for i in range(32):
        y = (centre + rnd.randrange(-spread, spread + 1)) & 255 if rnd.random() < .9 else rnd.choice((208, 215, 217, 254, 255, 0))
        if y == 216 and rnd.random() < .9: y = 217
        x = rnd.choice((0, 1, 7, 8, 31, 32, 33, 240, 248, 254, 255, rnd.randrange(256), rnd.randrange(256), rnd.randrange(64)))
        v[attr+4*i:attr+4*i+3] = bytes((y, x, rnd.randrange(256)))
        flags = rnd.choice((0, 0, 32, 64, 96, 128, 160, 192, 224))
        for r in range(16):
            f = flags if rnd.random() < .8 else rnd.randrange(8) << 5
            v[(attr - 512 + 16*i + r) & 131071] = f | (0 if rnd.random() < .2 else rnd.randrange(16)) | (rnd.randrange(2) << 4)
    if rnd.random() < .3: v[attr + 4*rnd.randrange(33) & 131071 if rnd.random() < .8 else attr] = 216
    r6 = rnd.randrange(64); pat = r6 * 2048
    for a in range(pat, pat + 2048):
        if rnd.random() < .5: v[a] = rnd.choice((0, 0, 255, 128, 1))
    regs = {0: mode // 2, 1: 64 | rnd.randrange(4), 2: rnd.choice((31, 63, 127)), 3: 255, 4: 3, 5: r5, 6: r6, 7: rnd.randrange(256),
            8: rnd.choice((8, 8, 40, 40, 10, 72, 136, 232)), 9: rnd.choice((0, 128)), 10: 0, 11: r11, 12: 0, 13: 0,
            23: rnd.choice((0, 0, 1, 130, 255, rnd.randrange(256))), 25: 0, 26: 0, 27: 0}
    if machine == 2 and rnd.random() < .6:
        regs[25] = rnd.choice((0, 2, 3, 8, 8, 10, 24, 11)); regs[26] = rnd.randrange(64); regs[27] = rnd.randrange(8)
    vs = rnd.randrange(256)
    cases.append((machine, regs, vs)); blob += v
(tmp/'v.bin').write_bytes(blob)
src = f'''REQUIRE-EXTENSION ALSO EXTENSION
TRUE DIAGNOSTICS-TO-STDERR TRUE STDOUT-BINARY THROW PREVIOUS
INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS DECIMAL
2 MACHINE ! LOAD-CBIOS 0 MAPPER ! MSX-RESET
S" {(tmp/'v.bin').as_posix()}" R/O BIN OPEN-FILE THROW CONSTANT FH
: SEND STDOUT WRITE-FILE THROW ;
CREATE ST 32 ALLOT
: LINES ACTIVE-LINES 0 DO
  I 15 AND 0= IF 0 S2-HIT ! 0 S2-X ! 0 S2-Y ! THEN
  I 31 AND 0= IF VSTATUS @ 31 AND VSTATUS ! THEN
  I MACHINE @ 2 = IF V3-LINE ELSE V2-RGB-LINE THEN
  VSTATUS @ ST ! S2-X @ ST 8 + ! S2-Y @ ST 16 + ! S2-HIT @ ST 24 + !
  ST 32 SEND SPR2 256 SEND
  PICTURE I V2-OFFSET + 512 * + 512 SEND RGB-PICTURE I V2-OFFSET + 2048 * + 2048 SEND
 LOOP DEPTH IF -4 THROW THEN ;
'''
for m, regs, vs in cases:
    src += f'{m} MACHINE ! PAL-ALL VRAM 131072 FH READ-FILE THROW DROP ' + ' '.join(f'{x} VREG {r} + C!' for r, x in regs.items()) + f' {vs} VSTATUS ! LINES\n'
(tmp/'t.fs').write_text(src + 'BYE\n')
out = []
for root in sys.argv[3:5]:
    p = subprocess.run(['sigma', str(tmp/'t.fs')], cwd=root, capture_output=True, timeout=900)
    assert p.returncode == 0, p.stderr[-1500:]
    out.append(p.stdout)
REC = 32 + 256 + 512 + 2048
a, b = out; total = sum(212 if c[1][9] & 128 else 192 for c in cases)
assert len(a) == len(b) == total * REC, (len(a), len(b), total * REC)
k = 0; seen = dict(lines=total, blank=0, sprite=0, collision_latched=0, s0_collision=0, overflow9=0, yjk=0, bad=0)
for n, (m, regs, vs) in enumerate(cases):
    for y in range(212 if regs[9] & 128 else 192):
        x, z = a[k*REC:(k+1)*REC], b[k*REC:(k+1)*REC]; k += 1
        if x != z:
            seen['bad'] += 1
            if seen['bad'] < 5: print('DIFF', n, y, m, regs, next(i for i in range(REC) if x[i] != z[i]))
        seen['blank' if not any(x[32:288]) else 'sprite'] += 1
        seen['s0_collision'] += bool(x[0] & 32); seen['overflow9'] += bool(x[0] & 64)
        seen['collision_latched'] += x[24]; seen['yjk'] += m == 2 and bool(regs[25] & 8) and regs[0] in (10, 14)
print(f'seed {seed} cases {N}', seen)
import shutil; shutil.rmtree(tmp)
sys.exit(bool(seen['bad']))
